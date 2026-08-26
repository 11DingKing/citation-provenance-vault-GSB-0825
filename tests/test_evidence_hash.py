"""Tests for hash-driven staleness of evidence links."""
from __future__ import annotations

from tests.helpers import (
    create_claim,
    create_edition,
    create_source_block,
    create_work,
    evidence_payload,
)


def test_retranscription_marks_matching_evidence_stale(client):
    work = create_work(client, "Hash Work")
    edition = create_edition(client, work["id"], "Ed A")
    block = create_source_block(client, edition["id"], "p-a", 0, "Original block text.")

    claim = create_claim(
        client,
        work["id"],
        "Claim relying on the original transcription.",
        evidence=[evidence_payload(block, 0, 8)],
    )
    assert claim["supportCount"] == 1
    assert claim["evidence"][0]["status"] == "ACTIVE"

    # Re-transcribe the block: hash changes, so the pinned evidence goes STALE.
    resp = client.put(
        f"/source-blocks/{block['id']}", json={"text": "Corrected, different text."}
    )
    assert resp.status_code == 200
    assert resp.json()["contentSha256"] != block["contentSha256"]

    refreshed = client.get(f"/claims/{claim['id']}").json()
    assert refreshed["evidence"][0]["status"] == "STALE"
    # STALE evidence is excluded from support counting.
    assert refreshed["supportCount"] == 0


def test_retranscription_to_same_text_keeps_evidence_active(client):
    work = create_work(client, "Hash Work Same")
    edition = create_edition(client, work["id"], "Ed A")
    block = create_source_block(client, edition["id"], "p-a", 0, "Stable text.")
    claim = create_claim(
        client,
        work["id"],
        "Claim whose block is rewritten to identical text.",
        evidence=[evidence_payload(block, 0, 6)],
    )

    resp = client.put(f"/source-blocks/{block['id']}", json={"text": "Stable text."})
    assert resp.status_code == 200
    assert resp.json()["contentSha256"] == block["contentSha256"]

    refreshed = client.get(f"/claims/{claim['id']}").json()
    assert refreshed["evidence"][0]["status"] == "ACTIVE"
    assert refreshed["supportCount"] == 1


def test_stale_evidence_is_not_silently_repointed(client):
    """A stale link must keep its ORIGINAL pinned hash, not adopt the new one."""
    work = create_work(client, "Hash Work Pin")
    edition = create_edition(client, work["id"], "Ed A")
    block = create_source_block(client, edition["id"], "p-a", 0, "First version.")
    original_sha = block["contentSha256"]
    claim = create_claim(
        client,
        work["id"],
        "Claim to verify pinned hash is preserved.",
        evidence=[evidence_payload(block, 0, 5)],
    )

    client.put(f"/source-blocks/{block['id']}", json={"text": "Second version!!"})

    refreshed = client.get(f"/claims/{claim['id']}").json()
    link = refreshed["evidence"][0]
    assert link["status"] == "STALE"
    # The evidence still records what the submitter originally observed.
    assert link["sourceSha256"] == original_sha
