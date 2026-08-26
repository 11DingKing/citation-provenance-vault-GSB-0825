"""Shared helpers for API tests."""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.services.hashing import sha256_text


def create_work(client: TestClient, title: str, author: str | None = None) -> dict:
    resp = client.post("/works", json={"title": title, "author": author})
    assert resp.status_code == 201, resp.text
    return resp.json()


def create_edition(
    client: TestClient, work_id: int, label: str, year: int | None = None
) -> dict:
    resp = client.post(
        "/editions", json={"workId": work_id, "label": label, "year": year}
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def create_source_block(
    client: TestClient, edition_id: int, page_label: str, block_index: int, text: str
) -> dict:
    resp = client.post(
        "/source-blocks",
        json={
            "editionId": edition_id,
            "pageLabel": page_label,
            "blockIndex": block_index,
            "text": text,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def create_claim(
    client: TestClient,
    work_id: int,
    original_text: str,
    evidence: list[dict] | None = None,
    submitted_by: str = "tester",
) -> dict:
    resp = client.post(
        "/claims",
        json={
            "workId": work_id,
            "originalText": original_text,
            "submittedBy": submitted_by,
            "evidence": evidence or [],
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def evidence_payload(block: dict, char_start: int, char_end: int, sha: str | None = None) -> dict:
    """Build an evidence-link payload for a given source block dict."""
    return {
        "editionId": block["editionId"],
        "sourceBlockId": block["id"],
        "pageLabel": block["pageLabel"],
        "blockIndex": block["blockIndex"],
        "charStart": char_start,
        "charEnd": char_end,
        "sourceSha256": sha if sha is not None else block["contentSha256"],
    }


def sha_of(text: str) -> str:
    return sha256_text(text)
