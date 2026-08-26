from fastapi.testclient import TestClient

from tests.helpers import create_claim, create_edition, create_source_block, create_work


def test_submitter_statement_is_stored_verbatim(client: TestClient):
    work = create_work(client, "原句保留测试")
    edition = create_edition(client, work["id"], year=1999)
    create_source_block(client, edition["id"], "一段可供引用的文本内容。", page=1, block=1)

    weird_statement = "  这是 提交者 的【原句】，含 空格 和标点，不得被改写！  "
    claim = create_claim(
        client,
        work["id"],
        weird_statement,
        evidence=[
            {
                "edition_id": edition["id"],
                "page_number": 1,
                "block_seq": 1,
                "char_start": 0,
                "char_end": 6,
            }
        ],
    )
    assert claim["submitter_statement"] == weird_statement


def test_claim_can_be_created_without_evidence(client: TestClient):
    work = create_work(client, "无证据主张")
    claim = create_claim(client, work["id"], "提交者原句：暂无证据的主张。")
    assert claim["active_evidence_count"] == 0
    assert claim["stale_evidence_count"] == 0
    assert claim["current_conclusion"] is None
    assert claim["current_review_seq"] == 0


def test_unified_error_format_on_not_found(client: TestClient):
    import uuid

    resp = client.get(f"/claims/{uuid.uuid4()}")
    assert resp.status_code == 404
    body = resp.json()
    assert "error" in body
    assert set(body["error"].keys()) == {"code", "message", "details"}
    assert body["error"]["code"] == "NOT_FOUND"


def test_unified_error_format_on_validation_error(client: TestClient):
    resp = client.post("/works", json={"display_title": ""})
    assert resp.status_code == 422
    body = resp.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"


def test_health_endpoint(client: TestClient):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_openapi_docs_available(client: TestClient):
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    spec = resp.json()
    assert spec["info"]["title"] == "Citation Provenance Vault"
    assert "/works" in spec["paths"]
    assert "/claims/{claim_id}/reviews" in spec["paths"]


def test_add_evidence_link_to_existing_claim(client: TestClient):
    work = create_work(client, "追加证据测试")
    edition = create_edition(client, work["id"], year=2010)
    create_source_block(client, edition["id"], "另一段可供引用的文本。", page=1, block=1)
    claim = create_claim(client, work["id"], "提交者原句：初始无证据。")

    resp = client.post(
        f"/claims/{claim['id']}/evidence-links",
        json={
            "edition_id": edition["id"],
            "page_number": 1,
            "block_seq": 1,
            "char_start": 0,
            "char_end": 7,
        },
    )
    assert resp.status_code == 201, resp.text
    detail = client.get(f"/claims/{claim['id']}").json()
    assert detail["active_evidence_count"] == 1
