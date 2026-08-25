import threading

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.errors import ConflictError
from app.models import Claim
from app.schemas import ReviewCreate
from app.services import review_service
from tests.helpers import create_claim, create_work


def _create_claim(client: TestClient) -> dict:
    work = create_work(client, "并发审核作品")
    return create_claim(client, work["id"], "提交者原句：待并发审核。")


def test_first_review_succeeds_with_expected_seq_zero(client: TestClient):
    claim = _create_claim(client)
    resp = client.post(
        f"/claims/{claim['id']}/reviews",
        headers={"Idempotency-Key": "key-1"},
        json={
            "reviewer_id": "reviewer-1",
            "conclusion": "SUPPORTED",
            "rationale": "证据充分",
            "expected_review_seq": 0,
        },
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["review_seq"] == 1
    assert body["conclusion"] == "SUPPORTED"

    claim_resp = client.get(f"/claims/{claim['id']}").json()
    assert claim_resp["current_review_seq"] == 1
    assert claim_resp["current_conclusion"] == "SUPPORTED"


def test_stale_expected_seq_returns_409(client: TestClient):
    claim = _create_claim(client)
    first = client.post(
        f"/claims/{claim['id']}/reviews",
        headers={"Idempotency-Key": "key-1"},
        json={
            "reviewer_id": "reviewer-1",
            "conclusion": "SUPPORTED",
            "expected_review_seq": 0,
        },
    )
    assert first.status_code == 201

    stale = client.post(
        f"/claims/{claim['id']}/reviews",
        headers={"Idempotency-Key": "key-2"},
        json={
            "reviewer_id": "reviewer-2",
            "conclusion": "CONTRADICTED",
            "expected_review_seq": 0,
        },
    )
    assert stale.status_code == 409
    err = stale.json()["error"]
    assert err["code"] == "REVIEW_SEQ_CONFLICT"
    assert err["details"]["currentReviewSeq"] == 1
    assert err["details"]["expectedReviewSeq"] == 0


def test_concurrent_reviews_one_wins_one_gets_409(client: TestClient):
    claim = _create_claim(client)
    claim_id = claim["id"]

    results: list[Exception | str] = []
    barrier = threading.Barrier(2)

    def worker(reviewer: str, key: str):
        session = SessionLocal()
        try:
            barrier.wait()
            try:
                review, created = review_service.create_review(
                    session,
                    claim_id,
                    ReviewCreate(
                        reviewer_id=reviewer,
                        conclusion="SUPPORTED",
                        expected_review_seq=0,
                    ),
                    idempotency_key=key,
                )
                session.commit()
                results.append(f"OK:{reviewer}:{review.review_seq}")
            except ConflictError as exc:
                session.rollback()
                results.append(exc)
        finally:
            session.close()

    t1 = threading.Thread(target=worker, args=("reviewer-A", "concurrent-key-A"))
    t2 = threading.Thread(target=worker, args=("reviewer-B", "concurrent-key-B"))
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    successes = [r for r in results if isinstance(r, str) and r.startswith("OK:")]
    conflicts = [r for r in results if isinstance(r, ConflictError)]
    assert len(successes) == 1, results
    assert len(conflicts) == 1, results
    assert successes[0] in ("OK:reviewer-A:1", "OK:reviewer-B:1")
    assert conflicts[0].code == "REVIEW_SEQ_CONFLICT"

    claim_resp = client.get(f"/claims/{claim_id}").json()
    assert claim_resp["current_review_seq"] == 1
    reviews = client.get(f"/claims/{claim_id}/reviews").json()
    assert len(reviews) == 1


def test_idempotent_review_replays_same_decision(client: TestClient):
    claim = _create_claim(client)
    payload = {
        "reviewer_id": "reviewer-X",
        "conclusion": "INSUFFICIENT",
        "expected_review_seq": 0,
    }
    first = client.post(
        f"/claims/{claim['id']}/reviews",
        headers={"Idempotency-Key": "idem-42"},
        json=payload,
    )
    assert first.status_code == 201

    second = client.post(
        f"/claims/{claim['id']}/reviews",
        headers={"Idempotency-Key": "idem-42"},
        json=payload,
    )
    assert second.status_code == 200
    assert second.json()["id"] == first.json()["id"]

    reviews = client.get(f"/claims/{claim['id']}/reviews").json()
    assert len(reviews) == 1


def test_missing_idempotency_key_rejected(client: TestClient):
    claim = _create_claim(client)
    resp = client.post(
        f"/claims/{claim['id']}/reviews",
        json={
            "reviewer_id": "reviewer",
            "conclusion": "SUPPORTED",
            "expected_review_seq": 0,
        },
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "MISSING_IDEMPOTENCY_KEY"


def test_invalid_conclusion_rejected(client: TestClient):
    claim = _create_claim(client)
    resp = client.post(
        f"/claims/{claim['id']}/reviews",
        headers={"Idempotency-Key": "bad-conclusion"},
        json={
            "reviewer_id": "reviewer",
            "conclusion": "MAYBE",
            "expected_review_seq": 0,
        },
    )
    assert resp.status_code == 422
