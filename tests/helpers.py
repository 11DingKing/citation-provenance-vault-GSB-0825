from fastapi.testclient import TestClient


def create_work(client: TestClient, title: str = "测试作品", author: str | None = None) -> dict:
    resp = client.post("/works", json={"display_title": title, "author_display": author})
    assert resp.status_code == 201, resp.text
    return resp.json()


def create_edition(
    client: TestClient,
    work_id: str,
    year: int | None = None,
    label: str | None = "test-edition",
) -> dict:
    resp = client.post(
        "/editions",
        json={"work_id": work_id, "edition_year": year, "edition_label": label},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def create_source_block(
    client: TestClient,
    edition_id: str,
    text: str,
    page: int = 1,
    block: int = 1,
) -> dict:
    resp = client.post(
        "/source-blocks",
        json={
            "edition_id": edition_id,
            "page_number": page,
            "block_seq": block,
            "text": text,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def create_claim(
    client: TestClient,
    work_id: str,
    statement: str,
    evidence: list[dict] | None = None,
    claimant: str = "tester",
) -> dict:
    payload = {
        "work_id": work_id,
        "submitter_statement": statement,
        "claimant": claimant,
        "evidence_links": evidence or [],
    }
    resp = client.post("/claims", json=payload)
    assert resp.status_code == 201, resp.text
    return resp.json()


def post_review(
    client: TestClient,
    claim_id: str,
    reviewer: str,
    conclusion: str,
    expected_seq: int,
    idempotency_key: str,
    rationale: str | None = None,
):
    return client.post(
        f"/claims/{claim_id}/reviews",
        headers={"Idempotency-Key": idempotency_key},
        json={
            "reviewer_id": reviewer,
            "conclusion": conclusion,
            "rationale": rationale,
            "expected_review_seq": expected_seq,
        },
    )
