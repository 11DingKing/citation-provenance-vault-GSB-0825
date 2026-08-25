import json

from app.db import SessionLocal
from app.seed import FIXTURE_PATH, seed_synthetic


def test_synthetic_fixture_is_marked_and_seeds(client):
    data = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    assert data["synthetic"] is True
    assert "合成" in data["notice"]
    for block in data["blocks"]:
        assert block["page_label"].startswith("SYN-")

    db = SessionLocal()
    try:
        result = seed_synthetic(db)
    finally:
        db.close()
    assert result["status"] == "seeded"
    assert len(result["claims"]) == 2

    db = SessionLocal()
    try:
        repeat = seed_synthetic(db)
    finally:
        db.close()
    assert repeat["status"] == "already_seeded"

    works = client.get("/works").json()
    work = next(w for w in works if "红楼梦" in w["title"])
    assert "合成" in work["title"]

    editions = client.get(f"/works/{work['id']}/editions").json()
    assert len(editions) == 1
    assert "合成" in editions[0]["edition_label"]
    assert editions[0]["edition_year"] is None

    blocks = client.get(f"/editions/{editions[0]['id']}/blocks").json()
    assert len(blocks) == 3
    assert all(b["page_label"].startswith("SYN-") for b in blocks)

    page = client.get(f"/works/{work['id']}/claims").json()
    assert page["total"] == 2

    supported = [c for c in page["items"] if c["current_verdict"] == "SUPPORTED"]
    unreviewed = [c for c in page["items"] if c["current_verdict"] is None]
    assert len(supported) == 1
    assert len(unreviewed) == 1
    assert supported[0]["active_evidence_count"] == 1

    detail = client.get(f"/claims/{supported[0]['id']}").json()
    assert len(detail["reviews"]) == 1
    assert detail["reviews"][0]["seq"] == 1
    evidence = detail["evidence"][0]
    assert evidence["status"] == "ACTIVE"
    block = next(b for b in blocks if b["id"] == evidence["source_block_id"])
    assert evidence["source_sha256"] == block["sha256"]
    snippet = block["text"][evidence["char_start"]:evidence["char_end"]]
    assert snippet == "我并未做过有碍旁人的事"
