from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import text


def _make_claim(client, work_id):
    return client.post("/claims", json={
        "workId": work_id, "submitter": "alice", "originalSentence": "待审核主张",
    }).json()["claimId"]


def test_review_flow_latest_seq_wins(client, basic):
    work_id, _, _ = basic
    claim_id = _make_claim(client, work_id)

    r1 = client.post(f"/claims/{claim_id}/reviews", json={
        "verdict": "SUPPORTED", "reviewer": "rev1", "expectedReviewSeq": 0,
    }, headers={"Idempotency-Key": "k1"})
    assert r1.status_code == 201
    assert r1.json()["seq"] == 1

    detail = client.get(f"/claims/{claim_id}").json()
    assert detail["currentVerdict"] == "SUPPORTED"
    assert detail["currentReviewSeq"] == 1

    r2 = client.post(f"/claims/{claim_id}/reviews", json={
        "verdict": "CONTRADICTED", "reviewer": "rev2", "expectedReviewSeq": 1,
    }, headers={"Idempotency-Key": "k2"})
    assert r2.status_code == 201
    assert r2.json()["seq"] == 2

    detail = client.get(f"/claims/{claim_id}").json()
    assert detail["currentVerdict"] == "CONTRADICTED"
    assert detail["currentReviewSeq"] == 2
    assert [rev["seq"] for rev in detail["reviews"]] == [1, 2]


def test_review_with_stale_expected_seq_returns_409(client, basic):
    work_id, _, _ = basic
    claim_id = _make_claim(client, work_id)
    client.post(f"/claims/{claim_id}/reviews", json={
        "verdict": "SUPPORTED", "reviewer": "rev1", "expectedReviewSeq": 0,
    }, headers={"Idempotency-Key": "k1"})

    r = client.post(f"/claims/{claim_id}/reviews", json={
        "verdict": "INSUFFICIENT", "reviewer": "rev2", "expectedReviewSeq": 0,
    }, headers={"Idempotency-Key": "k2"})
    assert r.status_code == 409
    err = r.json()["error"]
    assert err["code"] == "CONFLICT"
    assert err["details"]["currentReviewSeq"] == 1


def test_review_idempotency_key_replay(client, basic):
    work_id, _, _ = basic
    claim_id = _make_claim(client, work_id)
    payload = {"verdict": "SUPPORTED", "reviewer": "rev1", "rationale": "证据充分",
               "expectedReviewSeq": 0}

    first = client.post(f"/claims/{claim_id}/reviews", json=payload,
                        headers={"Idempotency-Key": "dup-key"})
    second = client.post(f"/claims/{claim_id}/reviews", json=payload,
                         headers={"Idempotency-Key": "dup-key"})
    assert first.status_code == 201
    assert second.status_code == 200
    assert second.json()["id"] == first.json()["id"]

    detail = client.get(f"/claims/{claim_id}").json()
    assert len(detail["reviews"]) == 1


@pytest.mark.parametrize("field,value", [
    ("verdict", "CONTRADICTED"),
    ("reviewer", "rev2"),
    ("rationale", "改动了理由"),
    ("expectedReviewSeq", 1),
])
def test_same_key_different_body_returns_409(client, basic, field, value):
    work_id, _, _ = basic
    claim_id = _make_claim(client, work_id)
    base = {"verdict": "SUPPORTED", "reviewer": "rev1", "rationale": "证据充分",
            "expectedReviewSeq": 0}
    first = client.post(f"/claims/{claim_id}/reviews", json=base,
                        headers={"Idempotency-Key": "reuse-key"})
    assert first.status_code == 201

    mutated = {**base, field: value}
    r = client.post(f"/claims/{claim_id}/reviews", json=mutated,
                    headers={"Idempotency-Key": "reuse-key"})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED"

    detail = client.get(f"/claims/{claim_id}").json()
    assert len(detail["reviews"]) == 1
    assert detail["currentVerdict"] == "SUPPORTED"


def test_same_key_null_vs_text_rationale_returns_409(client, basic):
    work_id, _, _ = basic
    claim_id = _make_claim(client, work_id)
    first = client.post(f"/claims/{claim_id}/reviews", json={
        "verdict": "SUPPORTED", "reviewer": "rev1", "expectedReviewSeq": 0,
    }, headers={"Idempotency-Key": "null-rationale"})
    assert first.status_code == 201

    r = client.post(f"/claims/{claim_id}/reviews", json={
        "verdict": "SUPPORTED", "reviewer": "rev1", "rationale": "后补的理由",
        "expectedReviewSeq": 0,
    }, headers={"Idempotency-Key": "null-rationale"})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED"


def test_same_key_different_claim_returns_409(client, basic):
    work_id, _, _ = basic
    claim_a = _make_claim(client, work_id)
    claim_b = _make_claim(client, work_id)
    payload = {"verdict": "SUPPORTED", "reviewer": "rev1", "expectedReviewSeq": 0}
    first = client.post(f"/claims/{claim_a}/reviews", json=payload,
                        headers={"Idempotency-Key": "cross-claim"})
    assert first.status_code == 201

    r = client.post(f"/claims/{claim_b}/reviews", json=payload,
                    headers={"Idempotency-Key": "cross-claim"})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED"


def test_concurrent_same_key_same_body_replays(client, basic):
    work_id, _, _ = basic
    claim_id = _make_claim(client, work_id)

    from fastapi.testclient import TestClient
    from app.main import app

    def review():
        c = TestClient(app)
        return c.post(f"/claims/{claim_id}/reviews", json={
            "verdict": "SUPPORTED", "reviewer": "rev1", "expectedReviewSeq": 0,
        }, headers={"Idempotency-Key": "same-key"})

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda _: review(), range(2)))

    assert sorted(r.status_code for r in responses) == [200, 201]
    assert len({r.json()["id"] for r in responses}) == 1
    detail = client.get(f"/claims/{claim_id}").json()
    assert len(detail["reviews"]) == 1


def test_concurrent_same_key_different_body_one_201_one_409(client, basic):
    work_id, _, _ = basic
    claim_id = _make_claim(client, work_id)

    from fastapi.testclient import TestClient
    from app.main import app

    def review(verdict):
        c = TestClient(app)
        return c.post(f"/claims/{claim_id}/reviews", json={
            "verdict": verdict, "reviewer": "rev1", "expectedReviewSeq": 0,
        }, headers={"Idempotency-Key": "conflict-key"}).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(review, ["SUPPORTED", "CONTRADICTED"]))

    assert sorted(results) == [201, 409]
    detail = client.get(f"/claims/{claim_id}").json()
    assert len(detail["reviews"]) == 1


def test_review_missing_idempotency_key(client, basic):
    work_id, _, _ = basic
    claim_id = _make_claim(client, work_id)
    r = client.post(f"/claims/{claim_id}/reviews", json={
        "verdict": "SUPPORTED", "reviewer": "rev1", "expectedReviewSeq": 0,
    })
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_review_invalid_verdict_rejected(client, basic):
    work_id, _, _ = basic
    claim_id = _make_claim(client, work_id)
    r = client.post(f"/claims/{claim_id}/reviews", json={
        "verdict": "MAYBE", "reviewer": "rev1", "expectedReviewSeq": 0,
    }, headers={"Idempotency-Key": "kx"})
    assert r.status_code == 422


def test_concurrent_reviews_one_201_one_409(client, basic):
    work_id, _, _ = basic
    claim_id = _make_claim(client, work_id)

    from fastapi.testclient import TestClient
    from app.main import app

    def review(key, reviewer):
        c = TestClient(app)
        return c.post(f"/claims/{claim_id}/reviews", json={
            "verdict": "SUPPORTED", "reviewer": reviewer, "expectedReviewSeq": 0,
        }, headers={"Idempotency-Key": key}).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda a: review(*a), [("ck-a", "revA"), ("ck-b", "revB")]))

    assert sorted(results) == [201, 409]
    detail = client.get(f"/claims/{claim_id}").json()
    assert len(detail["reviews"]) == 1
    assert detail["currentReviewSeq"] == 1


def test_review_decisions_are_immutable_at_db_level(client, basic):
    work_id, _, _ = basic
    claim_id = _make_claim(client, work_id)
    client.post(f"/claims/{claim_id}/reviews", json={
        "verdict": "SUPPORTED", "reviewer": "rev1", "expectedReviewSeq": 0,
    }, headers={"Idempotency-Key": "imm-1"})

    from app.db import engine
    with pytest.raises(Exception):
        with engine.begin() as conn:
            conn.execute(text("UPDATE review_decisions SET verdict = 'CONTRADICTED'"))
    with pytest.raises(Exception):
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM review_decisions"))
