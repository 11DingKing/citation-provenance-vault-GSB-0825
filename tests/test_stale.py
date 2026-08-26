def _setup_claim_with_evidence(client, basic):
    work_id, edition_id, block = basic
    claim = client.post("/claims", json={
        "workId": work_id, "submitter": "alice", "originalSentence": "有证据的主张",
    }).json()
    ev = client.post(f"/claims/{claim['claimId']}/evidence", json={
        "editionId": edition_id, "pageNo": 1, "blockIndex": 0,
        "charStart": 0, "charEnd": len(block["text"]),
        "sourceSha256": block["sha256"],
    })
    assert ev.status_code == 201
    assert ev.json()["status"] == "ACTIVE"
    return claim["claimId"], edition_id, block, ev.json()


def test_hash_change_marks_evidence_stale_and_excludes_from_support(client, basic):
    claim_id, edition_id, block, link = _setup_claim_with_evidence(client, basic)
    old_sha = block["sha256"]

    detail = client.get(f"/claims/{claim_id}").json()
    assert detail["activeEvidence"] == 1 and detail["staleEvidence"] == 0

    r = client.patch(f"/editions/{edition_id}/blocks", json={
        "pageNo": 1, "blockIndex": 0, "text": "篡改后的文本块内容。",
    })
    assert r.status_code == 200
    assert r.json()["staleMarked"] == 1
    assert r.json()["block"]["sha256"] != old_sha

    detail = client.get(f"/claims/{claim_id}").json()
    assert detail["activeEvidence"] == 0
    assert detail["staleEvidence"] == 1

    stale_link = detail["evidence"][0]
    # 旧证据不静默更新：提交时哈希与快照原样保留。
    assert stale_link["status"] == "STALE"
    assert stale_link["sourceSha256"] == old_sha
    assert stale_link["excerpt"] == block["text"]

    # 检索口径同样把 STALE 排除出支持计数。
    page = client.get("/claims", params={"workId": detail["workId"]}).json()
    item = next(i for i in page["items"] if i["claimId"] == claim_id)
    assert item["activeEvidence"] == 0
    assert item["staleEvidence"] == 1


def test_unchanged_hash_keeps_evidence_active(client, basic):
    claim_id, edition_id, block, link = _setup_claim_with_evidence(client, basic)

    # 块被重写成不同来源但内容相同的文本（哈希不变）时，证据保持 ACTIVE。
    r = client.patch(f"/editions/{edition_id}/blocks", json={
        "pageNo": 1, "blockIndex": 0, "text": block["text"],
    })
    assert r.status_code == 200
    assert r.json()["staleMarked"] == 0

    detail = client.get(f"/claims/{claim_id}").json()
    assert detail["activeEvidence"] == 1
    assert detail["evidence"][0]["status"] == "ACTIVE"
