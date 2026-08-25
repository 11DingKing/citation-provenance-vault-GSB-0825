def test_block_hash_change_marks_evidence_stale(client, helpers):
    work = helpers.create_work(client, "作品甲")
    edition = helpers.create_edition(client, work["id"], label="版本甲", year=2001)
    block = helpers.create_block(client, edition["id"], text="一二三四五六七八九十")
    claim = helpers.create_claim(client, work["id"], quote="主张一")
    evidence = helpers.add_evidence(client, claim["id"], edition["id"], 0, 4)
    old_sha = evidence["source_sha256"]
    assert old_sha == block["sha256"]

    patched = client.patch(
        f"/blocks/{block['id']}",
        json={"text": "一二三四五六七八九十。OCR 修订"},
    )
    assert patched.status_code == 200
    result = patched.json()
    assert result["stale_links_marked"] == 1
    assert result["block"]["sha256"] != old_sha

    detail = client.get(f"/claims/{claim['id']}").json()
    assert detail["active_evidence_count"] == 0
    assert detail["stale_evidence_count"] == 1
    stale_link = detail["evidence"][0]
    assert stale_link["status"] == "STALE"
    assert stale_link["source_sha256"] == old_sha
    assert stale_link["char_start"] == 0
    assert stale_link["char_end"] == 4
    assert stale_link["id"] == evidence["id"]

    re_patch_same = client.patch(
        f"/blocks/{block['id']}",
        json={"text": "一二三四五六七八九十。OCR 修订"},
    )
    assert re_patch_same.status_code == 200
    assert re_patch_same.json()["stale_links_marked"] == 0

    new_evidence = helpers.add_evidence(client, claim["id"], edition["id"], 0, 5)
    assert new_evidence["status"] == "ACTIVE"
    assert new_evidence["source_sha256"] != old_sha

    detail = client.get(f"/claims/{claim['id']}").json()
    assert detail["active_evidence_count"] == 1
    assert detail["stale_evidence_count"] == 1
    old_link = next(e for e in detail["evidence"] if e["id"] == evidence["id"])
    new_link = next(e for e in detail["evidence"] if e["id"] == new_evidence["id"])
    assert old_link["status"] == "STALE"
    assert new_link["status"] == "ACTIVE"

    listed = client.get("/claims").json()
    item = next(c for c in listed["items"] if c["id"] == claim["id"])
    assert item["active_evidence_count"] == 1
    assert item["stale_evidence_count"] == 1
