from fastapi.testclient import TestClient

from tests.helpers import create_claim, create_edition, create_source_block, create_work


def test_pagination_stable_order_and_no_overlap(client: TestClient):
    work = create_work(client, "分页测试作品 A")
    edition = create_edition(client, work["id"], year=1990)
    block = create_source_block(client, edition["id"], "分页用源文本内容。", page=1, block=1)

    total = 15
    for i in range(total):
        create_claim(
            client,
            work["id"],
            f"提交者原句：第 {i} 号主张。",
            evidence=[
                {
                    "edition_id": edition["id"],
                    "page_number": 1,
                    "block_seq": 1,
                    "char_start": 0,
                    "char_end": 5,
                }
            ],
            claimant=f"user-{i}",
        )

    page_size = 4
    seen_ids: list[str] = []
    offset = 0
    while True:
        resp = client.get(
            f"/works/{work['id']}/claims",
            params={"limit": page_size, "offset": offset},
        )
        assert resp.status_code == 200, resp.text
        page = resp.json()
        ids = [item["id"] for item in page["items"]]
        seen_ids.extend(ids)
        if offset == 0:
            assert page["total"] == total
        if not ids:
            break
        offset += page_size

    assert len(seen_ids) == total
    assert len(set(seen_ids)) == total

    full = client.get(
        f"/works/{work['id']}/claims", params={"limit": 100, "offset": 0}
    ).json()
    full_ids = [item["id"] for item in full["items"]]
    assert seen_ids == full_ids


def test_sort_order_normalized_title_year_nulls_last_then_claim_id(client: TestClient):
    work_b = create_work(client, "Beta Work")
    work_a = create_work(client, "Alpha Work")

    edition_a_late = create_edition(client, work_a["id"], year=2020)
    edition_a_early = create_edition(client, work_a["id"], year=1800)
    edition_a_none = create_edition(client, work_a["id"], year=None, label="no-year")
    create_source_block(client, edition_a_late["id"], "late", page=1, block=1)
    create_source_block(client, edition_a_early["id"], "early", page=1, block=1)
    create_source_block(client, edition_a_none["id"], "no-year", page=1, block=1)
    create_source_block(client, create_edition(client, work_b["id"], year=1900)["id"], "b", page=1, block=1)

    def claim_with_edition(work_id, edition_id, statement):
        return create_claim(
            client,
            work_id,
            statement,
            evidence=[
                {
                    "edition_id": edition_id,
                    "page_number": 1,
                    "block_seq": 1,
                    "char_start": 0,
                    "char_end": 3,
                }
            ],
        )

    c_none = claim_with_edition(work_a["id"], edition_a_none["id"], "no-year claim")
    c_early = claim_with_edition(work_a["id"], edition_a_early["id"], "early claim")
    c_late = claim_with_edition(work_a["id"], edition_a_late["id"], "late claim")

    resp = client.get(
        f"/works/{work_a['id']}/claims", params={"limit": 50, "offset": 0}
    )
    assert resp.status_code == 200
    ids = [item["id"] for item in resp.json()["items"]]
    assert ids == [c_early["id"], c_late["id"], c_none["id"]]


def test_pagination_respects_max_limit(client: TestClient):
    work = create_work(client, "上限测试")
    resp = client.get(
        f"/works/{work['id']}/claims", params={"limit": 9999, "offset": 0}
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"

    resp_ok = client.get(
        f"/works/{work['id']}/claims", params={"limit": 100, "offset": 0}
    )
    assert resp_ok.status_code == 200


def test_listing_claims_for_nonexistent_work_returns_404(client: TestClient):
    import uuid

    resp = client.get(
        f"/works/{uuid.uuid4()}/claims", params={"limit": 10, "offset": 0}
    )
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "NOT_FOUND"
