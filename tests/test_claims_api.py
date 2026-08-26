def test_create_claim_preserves_original_sentence_verbatim(client, basic):
    work_id, _, _ = basic
    sentence = "  原句必须  原样保存，含  多余空格与标点！？  "
    r = client.post("/claims", json={
        "workId": work_id, "submitter": "alice", "originalSentence": sentence,
    })
    assert r.status_code == 201
    body = r.json()
    assert body["originalSentence"] == sentence
    assert body["currentVerdict"] is None
    assert body["currentReviewSeq"] == 0
    assert body["activeEvidence"] == 0 and body["staleEvidence"] == 0

    detail = client.get(f"/claims/{body['claimId']}").json()
    assert detail["originalSentence"] == sentence


def test_unified_error_format_on_404(client):
    r = client.get("/claims/9999")
    assert r.status_code == 404
    err = r.json()["error"]
    assert err["code"] == "NOT_FOUND"
    assert err["message"]
    assert err["details"]["resource"] == "claim"


def test_unified_error_format_on_validation(client, basic):
    work_id, _, _ = basic
    r = client.post("/claims", json={"workId": work_id, "submitter": "", "originalSentence": "x"})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_evidence_with_mismatched_hash_is_recorded_stale(client, basic):
    work_id, edition_id, block = basic
    claim = client.post("/claims", json={
        "workId": work_id, "submitter": "alice", "originalSentence": "某主张",
    }).json()
    r = client.post(f"/claims/{claim['claimId']}/evidence", json={
        "editionId": edition_id, "pageNo": 1, "blockIndex": 0,
        "charStart": 0, "charEnd": len(block["text"]),
        "sourceSha256": "0" * 64,
    })
    assert r.status_code == 201
    assert r.json()["status"] == "STALE"
    assert r.json()["sourceSha256"] == "0" * 64


def test_evidence_char_range_out_of_bounds(client, basic):
    work_id, edition_id, block = basic
    claim = client.post("/claims", json={
        "workId": work_id, "submitter": "alice", "originalSentence": "某主张",
    }).json()
    r = client.post(f"/claims/{claim['claimId']}/evidence", json={
        "editionId": edition_id, "pageNo": 1, "blockIndex": 0,
        "charStart": 0, "charEnd": len(block["text"]) + 1,
        "sourceSha256": block["sha256"],
    })
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"
