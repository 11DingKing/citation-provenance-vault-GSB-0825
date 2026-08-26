from fastapi.testclient import TestClient

from tests.helpers import create_claim, create_edition, create_source_block, create_work


def test_evidence_captures_source_hash_at_submission(client: TestClient):
    work = create_work(client, "哈希测试作品")
    edition = create_edition(client, work["id"], year=2000)
    text = "这是用于哈希校验的源文本。"
    block = create_source_block(client, edition["id"], text, page=1, block=1)

    claim = create_claim(
        client,
        work["id"],
        "提交者原句：源文本包含“哈希校验”。",
        evidence=[
            {
                "edition_id": edition["id"],
                "page_number": 1,
                "block_seq": 1,
                "char_start": 0,
                "char_end": 10,
            }
        ],
    )

    assert claim["active_evidence_count"] == 1
    assert claim["stale_evidence_count"] == 0
    link = claim["evidence_links"][0]
    assert link["source_sha256_at_submission"] == block["sha256"]
    assert link["current_source_sha256"] == block["sha256"]
    assert link["status"] == "ACTIVE"


def test_source_text_change_marks_evidence_stale_and_excludes_from_support(
    client: TestClient,
):
    work = create_work(client, "哈希失效测试")
    edition = create_edition(client, work["id"], year=2001)
    original_text = "原始文本，将被修订。"
    block = create_source_block(client, edition["id"], original_text, page=1, block=1)

    claim = create_claim(
        client,
        work["id"],
        "提交者原句：证据指向原始文本。",
        evidence=[
            {
                "edition_id": edition["id"],
                "page_number": 1,
                "block_seq": 1,
                "char_start": 0,
                "char_end": 8,
            }
        ],
    )
    assert claim["active_evidence_count"] == 1

    revised_text = "修订后的文本，内容已改变。"
    resp = client.patch(
        f"/source-blocks/{block['id']}", json={"text": revised_text}
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["stale_evidence_count"] == 1
    assert body["source_block"]["sha256"] != block["sha256"]

    claim_resp = client.get(f"/claims/{claim['id']}")
    assert claim_resp.status_code == 200
    updated = claim_resp.json()
    assert updated["active_evidence_count"] == 0
    assert updated["stale_evidence_count"] == 1
    link = updated["evidence_links"][0]
    assert link["status"] == "STALE"
    assert link["source_sha256_at_submission"] == block["sha256"]
    assert link["current_source_sha256"] == body["source_block"]["sha256"]


def test_evidence_stays_active_when_text_reverted_to_same_hash(
    client: TestClient,
):
    work = create_work(client, "哈希同值更新")
    edition = create_edition(client, work["id"], year=2002)
    text = "同样的文本内容。"
    block = create_source_block(client, edition["id"], text, page=1, block=1)

    claim = create_claim(
        client,
        work["id"],
        "提交者原句：测试无变化更新。",
        evidence=[
            {
                "edition_id": edition["id"],
                "page_number": 1,
                "block_seq": 1,
                "char_start": 0,
                "char_end": 5,
            }
        ],
    )

    resp = client.patch(f"/source-blocks/{block['id']}", json={"text": text})
    assert resp.status_code == 200
    assert resp.json()["stale_evidence_count"] == 0

    updated = client.get(f"/claims/{claim['id']}").json()
    assert updated["active_evidence_count"] == 1
    assert updated["stale_evidence_count"] == 0


def test_claim_creation_rejects_evidence_to_missing_block(client: TestClient):
    work = create_work(client, "缺失块测试")
    edition = create_edition(client, work["id"])
    resp = client.post(
        "/claims",
        json={
            "work_id": work["id"],
            "submitter_statement": "提交者原句：指向不存在的块。",
            "evidence_links": [
                {
                    "edition_id": edition["id"],
                    "page_number": 9,
                    "block_seq": 9,
                    "char_start": 0,
                    "char_end": 5,
                }
            ],
        },
    )
    assert resp.status_code == 422
    err = resp.json()["error"]
    assert err["code"] == "SOURCE_BLOCK_NOT_FOUND"


def test_claim_creation_rejects_out_of_bounds_char_range(client: TestClient):
    work = create_work(client, "越界区间测试")
    edition = create_edition(client, work["id"])
    create_source_block(client, edition["id"], "短文本", page=1, block=1)
    resp = client.post(
        "/claims",
        json={
            "work_id": work["id"],
            "submitter_statement": "提交者原句：越界。",
            "evidence_links": [
                {
                    "edition_id": edition["id"],
                    "page_number": 1,
                    "block_seq": 1,
                    "char_start": 0,
                    "char_end": 100,
                }
            ],
        },
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "CHAR_RANGE_OUT_OF_BOUNDS"
