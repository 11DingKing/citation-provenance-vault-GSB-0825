from fastapi.testclient import TestClient

from tests.fixtures.dream_of_red_chamber import (
    SYNTHETIC_EDITION_LABEL,
    SYNTHETIC_NOTE,
    seed_dream_of_red_chamber,
)


def test_synthetic_fixture_seeds_and_is_explicitly_marked(client: TestClient, db):
    dataset = seed_dream_of_red_chamber(db)

    resp = client.get(f"/works/{dataset.work_id}")
    assert resp.status_code == 200
    work = resp.json()
    assert "合成测试" in work["display_title"]
    assert "SYNTHETIC" in work["note"]

    edition_resp = client.get(f"/editions/{dataset.edition_id}")
    assert edition_resp.status_code == 200
    edition = edition_resp.json()
    assert edition["edition_label"] == SYNTHETIC_EDITION_LABEL
    assert edition["edition_year"] is None
    assert "SYNTHETIC" in edition["note"]

    claims_resp = client.get(
        f"/works/{dataset.work_id}/claims", params={"limit": 100, "offset": 0}
    )
    assert claims_resp.status_code == 200
    items = claims_resp.json()["items"]
    assert len(items) == 3

    for item in items:
        detail = client.get(f"/claims/{item['id']}").json()
        assert detail["submitter_statement"].startswith("提交者原句：")
        assert "非系统生成" in detail["submitter_statement"]
        for link in detail["evidence_links"]:
            assert link["source_sha256_at_submission"]
            assert link["char_end"] > link["char_start"]
            block_resp = client.get(
                f"/source-blocks/{_find_block_id(db, link['edition_id'], link['page_number'], link['block_seq'])}"
            )
            block_text = block_resp.json()["text"]
            assert "合成测试文本" in block_text
            assert "非任何版本原文" in block_text
            assert link["char_end"] <= len(block_text)


def _find_block_id(db, edition_id, page_number, block_seq):
    from app.models import SourceBlock
    from sqlalchemy import select

    return db.scalar(
        select(SourceBlock.id).where(
            SourceBlock.edition_id == edition_id,
            SourceBlock.page_number == page_number,
            SourceBlock.block_seq == block_seq,
        )
    )
