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
