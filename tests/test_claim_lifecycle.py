def test_claim_lifecycle_review_seq_and_error_format(client, helpers):
    work = helpers.create_work(client, "  红楼梦 ")
    assert work["normalized_title"] == "红楼梦"

    edition = helpers.create_edition(client, work["id"], label="校本甲", year=1982)
    block = helpers.create_block(client, edition["id"], text="abcdefghij")

    claim = helpers.create_claim(
        client, work["id"], quote="原句必须原样保存：子曰云云"
    )
    assert claim["quote_text"] == "原句必须原样保存：子曰云云"
    assert claim["current_verdict"] is None
    assert claim["current_review_seq"] == 0
    assert claim["active_evidence_count"] == 0

    evidence = helpers.add_evidence(client, claim["id"], edition["id"], 0, 5)
    assert evidence["source_sha256"] == block["sha256"]
    assert evidence["status"] == "ACTIVE"
    assert evidence["page_label"] == "P-1"
    assert evidence["block_seq"] == 1

    bad_range = client.post(
        f"/claims/{claim['id']}/evidence",
        json={
            "edition_id": edition["id"],
            "page_label": "P-1",
            "block_seq": 1,
            "char_start": 9,
            "char_end": 20,
        },
    )
    assert bad_range.status_code == 422
    err = bad_range.json()["error"]
    assert err["code"] == "INVALID_CHAR_RANGE"
    assert err["details"]["blockTextLength"] == 10

    missing_block = client.post(
        f"/claims/{claim['id']}/evidence",
        json={
            "edition_id": edition["id"],
            "page_label": "P-999",
            "block_seq": 1,
            "char_start": 0,
            "char_end": 1,
        },
    )
    assert missing_block.status_code == 404
    assert missing_block.json()["error"]["code"] == "SOURCE_BLOCK_NOT_FOUND"

    no_key = client.post(
        f"/claims/{claim['id']}/reviews",
        json={
            "reviewer": "r1",
            "verdict": "SUPPORTED",
            "expected_review_seq": 0,
        },
    )
    assert no_key.status_code == 400
    assert no_key.json()["error"]["code"] == "MISSING_IDEMPOTENCY_KEY"

    r1 = helpers.review(client, claim["id"], "SUPPORTED", 0, "key-1")
    assert r1.status_code == 201
    assert r1.json()["seq"] == 1
    assert r1.json()["verdict"] == "SUPPORTED"

    replay = helpers.review(client, claim["id"], "SUPPORTED", 0, "key-1")
    assert replay.status_code == 200
    assert replay.json()["id"] == r1.json()["id"]
    assert replay.json()["seq"] == 1

    conflict = helpers.review(client, claim["id"], "CONTRADICTED", 0, "key-2")
    assert conflict.status_code == 409
    body = conflict.json()["error"]
    assert body["code"] == "REVIEW_SEQ_CONFLICT"
    assert body["details"]["currentReviewSeq"] == 1
    assert body["details"]["expectedReviewSeq"] == 0

    r2 = helpers.review(client, claim["id"], "CONTRADICTED", 1, "key-2")
    assert r2.status_code == 201
    assert r2.json()["seq"] == 2

    r3 = helpers.review(client, claim["id"], "INSUFFICIENT", 2, "key-3")
    assert r3.status_code == 201
    assert r3.json()["seq"] == 3

    detail = client.get(f"/claims/{claim['id']}").json()
    assert detail["current_verdict"] == "INSUFFICIENT"
    assert detail["current_review_seq"] == 3
    assert [rv["seq"] for rv in detail["reviews"]] == [3, 2, 1]
    assert detail["active_evidence_count"] == 1
    assert detail["stale_evidence_count"] == 0

    bad_verdict = client.post(
        f"/claims/{claim['id']}/reviews",
        json={
            "reviewer": "r2",
            "verdict": "HALLUCINATED",
            "expected_review_seq": 3,
        },
        headers={"Idempotency-Key": "key-bad"},
    )
    assert bad_verdict.status_code == 422
    assert bad_verdict.json()["error"]["code"] == "VALIDATION_ERROR"

    missing_claim = client.get("/claims/99999")
    assert missing_claim.status_code == 404
    assert missing_claim.json()["error"]["code"] == "CLAIM_NOT_FOUND"

    other_claim = helpers.create_claim(client, work["id"], quote="另一条主张")
    cross_key = helpers.review(
        client, other_claim["id"], "SUPPORTED", 0, "key-1"
    )
    assert cross_key.status_code == 409
    assert cross_key.json()["error"]["code"] == "IDEMPOTENCY_KEY_CONFLICT"
