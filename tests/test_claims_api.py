"""Tests for the core claims API: verbatim storage, evidence, no external calls."""
from __future__ import annotations

from tests.helpers import (
    create_claim,
    create_edition,
    create_source_block,
    create_work,
    evidence_payload,
)


def test_claim_stores_submitter_text_verbatim(client):
    work = create_work(client, "Some Work")
    original = "  作者原句：这是提交者一字不改的主张。  "
    claim = create_claim(client, work["id"], original)
    # Stored exactly as submitted -- no trimming, rewriting, or enrichment.
    assert claim["originalText"] == original
    assert claim["submittedBy"] == "tester"
    assert claim["status"] == "PENDING"
    assert claim["currentReviewSeq"] == 0
    assert claim["supportCount"] == 0


def test_claim_with_active_evidence_counts_support(client):
    work = create_work(client, "Work With Evidence")
    edition = create_edition(client, work["id"], "Ed A", year=2000)
    block = create_source_block(client, edition["id"], "p-a", 0, "Hello world of tests.")
    claim = create_claim(
        client,
        work["id"],
        "A claim backed by one active evidence link.",
        evidence=[evidence_payload(block, 0, 5)],
    )
    assert claim["supportCount"] == 1
    assert len(claim["evidence"]) == 1
    assert claim["evidence"][0]["status"] == "ACTIVE"
    assert claim["evidence"][0]["sourceSha256"] == block["contentSha256"]


def test_evidence_with_mismatched_hash_is_stale_on_arrival(client):
    work = create_work(client, "Work Mismatch")
    edition = create_edition(client, work["id"], "Ed A")
    block = create_source_block(client, edition["id"], "p-a", 0, "Canonical text.")
    bad_sha = "0" * 64
    claim = create_claim(
        client,
        work["id"],
        "Claim citing a hash that does not match.",
        evidence=[evidence_payload(block, 0, 5, sha=bad_sha)],
    )
    assert claim["evidence"][0]["status"] == "STALE"
    # STALE evidence must not count toward support.
    assert claim["supportCount"] == 0


def test_evidence_edition_mismatch_rejected(client):
    work = create_work(client, "Work Edition Mismatch")
    edition_a = create_edition(client, work["id"], "Ed A")
    edition_b = create_edition(client, work["id"], "Ed B")
    block = create_source_block(client, edition_a["id"], "p-a", 0, "Some text here.")
    payload = evidence_payload(block, 0, 4)
    payload["editionId"] = edition_b["id"]  # wrong edition for this block
    resp = client.post(
        "/claims",
        json={
            "workId": work["id"],
            "originalText": "Mismatched edition claim.",
            "submittedBy": "tester",
            "evidence": [payload],
        },
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"


def test_evidence_char_range_out_of_bounds_rejected(client):
    work = create_work(client, "Work OOB")
    edition = create_edition(client, work["id"], "Ed A")
    block = create_source_block(client, edition["id"], "p-a", 0, "short")
    payload = evidence_payload(block, 0, 999)  # beyond block length
    resp = client.post(
        "/claims",
        json={
            "workId": work["id"],
            "originalText": "Out of bounds evidence.",
            "submittedBy": "tester",
            "evidence": [payload],
        },
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"


def test_unknown_work_returns_unified_not_found(client):
    resp = client.get("/works/999999")
    assert resp.status_code == 404
    body = resp.json()
    assert set(body.keys()) == {"error"}
    assert body["error"]["code"] == "NOT_FOUND"
    assert "message" in body["error"]


def test_review_updates_claim_status_by_latest_seq(client):
    work = create_work(client, "Work Review Flow")
    claim = create_claim(client, work["id"], "A reviewable claim.")
    # First decision at seq 1.
    r1 = client.post(
        f"/claims/{claim['id']}/reviews",
        headers={"Idempotency-Key": "k1"},
        json={
            "verdict": "INSUFFICIENT",
            "rationale": "not enough yet",
            "reviewer": "alice",
            "expectedReviewSeq": 0,
        },
    )
    assert r1.status_code == 201
    # Second decision at seq 2 supersedes the first.
    r2 = client.post(
        f"/claims/{claim['id']}/reviews",
        headers={"Idempotency-Key": "k2"},
        json={
            "verdict": "SUPPORTED",
            "rationale": "evidence checks out",
            "reviewer": "bob",
            "expectedReviewSeq": 1,
        },
    )
    assert r2.status_code == 201
    fetched = client.get(f"/claims/{claim['id']}").json()
    assert fetched["currentReviewSeq"] == 2
    assert fetched["status"] == "SUPPORTED"
