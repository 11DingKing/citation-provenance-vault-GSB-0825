"""Tests for concurrent review and idempotency semantics."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from tests.helpers import create_claim, create_work


def _submit_review(client, claim_id, key, reviewer, expected_seq):
    return client.post(
        f"/claims/{claim_id}/reviews",
        headers={"Idempotency-Key": key},
        json={
            "verdict": "SUPPORTED",
            "rationale": f"decision by {reviewer}",
            "reviewer": reviewer,
            "expectedReviewSeq": expected_seq,
        },
    )


def test_concurrent_reviews_same_expected_seq_one_wins(client):
    work = create_work(client, "Concurrency Work")
    claim = create_claim(client, work["id"], "A hotly-contested claim.")
    claim_id = claim["id"]

    # Two reviewers race on expectedReviewSeq=0 -> both target seq 1.
    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_submit_review, client, claim_id, "rev-a", "alice", 0)
        f2 = pool.submit(_submit_review, client, claim_id, "rev-b", "bob", 0)
        r1, r2 = f1.result(), f2.result()

    statuses = sorted([r1.status_code, r2.status_code])
    assert statuses == [201, 409], (r1.status_code, r1.text, r2.status_code, r2.text)

    loser = r1 if r1.status_code == 409 else r2
    assert loser.json()["error"]["code"] == "CONFLICT"

    # Exactly one decision was recorded, at seq 1.
    reviews = client.get(f"/claims/{claim_id}/reviews").json()
    assert len(reviews) == 1
    assert reviews[0]["seq"] == 1


def test_idempotency_key_dedupes_repeated_request(client):
    work = create_work(client, "Idempotency Work")
    claim = create_claim(client, work["id"], "Claim reviewed with a retry.")
    claim_id = claim["id"]

    first = _submit_review(client, claim_id, "same-key", "alice", 0)
    assert first.status_code == 201
    first_id = first.json()["id"]

    # Same key + same claim -> returns the identical decision, no duplicate.
    retry = _submit_review(client, claim_id, "same-key", "alice", 0)
    assert retry.status_code in (200, 201)
    assert retry.json()["id"] == first_id

    reviews = client.get(f"/claims/{claim_id}/reviews").json()
    assert len(reviews) == 1


def test_stale_expected_seq_conflicts(client):
    work = create_work(client, "Stale Seq Work")
    claim = create_claim(client, work["id"], "Claim with an already-advanced log.")
    claim_id = claim["id"]

    assert _submit_review(client, claim_id, "k1", "alice", 0).status_code == 201
    # Reviewer with a stale view (expectedReviewSeq=0 again) collides on seq 1.
    conflict = _submit_review(client, claim_id, "k2", "bob", 0)
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "CONFLICT"


def test_concurrent_same_key_all_replay_first_response(client):
    """Regression: same key + same body concurrently -> one write, all replay.

    Previously the losing request could collide on uq_review_claim_seq and get
    a 409 instead of replaying the first decision. Every concurrent same-key
    request must now return the identical successful response, and no request
    may surface as a CONFLICT.
    """
    work = create_work(client, "Same-Key Concurrency Work")
    claim = create_claim(client, work["id"], "A claim hit by duplicate retries.")
    claim_id = claim["id"]

    # Fire many identical same-key requests at once to force the INSERT race.
    workers = 8
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [
            pool.submit(_submit_review, client, claim_id, "dup-key", "alice", 0)
            for _ in range(workers)
        ]
        responses = [f.result() for f in futures]

    # No request may fail: all replay the single recorded decision.
    codes = [r.status_code for r in responses]
    assert all(c in (200, 201) for c in codes), [
        (r.status_code, r.text) for r in responses
    ]
    assert not any(c == 409 for c in codes)

    # All responses are byte-for-byte the same decision.
    bodies = [r.json() for r in responses]
    first_id = bodies[0]["id"]
    assert all(b["id"] == first_id for b in bodies)
    assert all(b["seq"] == 1 for b in bodies)

    # Exactly one decision was persisted.
    reviews = client.get(f"/claims/{claim_id}/reviews").json()
    assert len(reviews) == 1
    assert reviews[0]["seq"] == 1


def test_same_key_different_body_returns_idempotency_key_reuse(client):
    work = create_work(client, "Key Reuse Work")
    claim = create_claim(client, work["id"], "A claim whose key gets misused.")
    claim_id = claim["id"]

    first = _submit_review(client, claim_id, "reuse-key", "alice", 0)
    assert first.status_code == 201

    # Same key, DIFFERENT body (different reviewer/rationale) -> reuse error.
    resp = client.post(
        f"/claims/{claim_id}/reviews",
        headers={"Idempotency-Key": "reuse-key"},
        json={
            "verdict": "CONTRADICTED",
            "rationale": "a completely different verdict",
            "reviewer": "bob",
            "expectedReviewSeq": 0,
        },
    )
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSE"

    # The mismatched request wrote nothing; only the first decision exists.
    reviews = client.get(f"/claims/{claim_id}/reviews").json()
    assert len(reviews) == 1
    assert reviews[0]["reviewer"] == "alice"


def test_concurrent_same_key_different_body_no_seq_conflict(client):
    """Same-key concurrent requests with differing bodies: one wins, others get
    IDEMPOTENCY_KEY_REUSE -- never a bare CONFLICT from the seq constraint."""
    work = create_work(client, "Same-Key Divergent Work")
    claim = create_claim(client, work["id"], "A claim with racing divergent keys.")
    claim_id = claim["id"]

    def _submit(reviewer):
        return client.post(
            f"/claims/{claim_id}/reviews",
            headers={"Idempotency-Key": "shared-key"},
            json={
                "verdict": "SUPPORTED",
                "rationale": f"rationale from {reviewer}",
                "reviewer": reviewer,
                "expectedReviewSeq": 0,
            },
        )

    reviewers = ["alice", "bob", "carol", "dave"]
    with ThreadPoolExecutor(max_workers=len(reviewers)) as pool:
        responses = [r.result() for r in [pool.submit(_submit, name) for name in reviewers]]

    codes = sorted(r.status_code for r in responses)
    # Exactly one winner (201); the rest are reuse rejections, never CONFLICT.
    assert codes.count(201) == 1, [(r.status_code, r.text) for r in responses]
    for r in responses:
        if r.status_code != 201:
            assert r.status_code == 409
            assert r.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSE"

    reviews = client.get(f"/claims/{claim_id}/reviews").json()
    assert len(reviews) == 1
