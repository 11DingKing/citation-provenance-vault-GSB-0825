"""Review service: append-only decisions with idempotency and concurrency.

Two guarantees, both enforced at the database layer:

* **Idempotency** -- the `(claim_id, idempotency_key)` unique constraint is used
  as an *atomic reservation*: concurrent requests with the same key race to
  INSERT, and only one row can exist. The loser rolls back and *replays* the
  winner's decision (identical body) or, if the body differs, gets
  `IDEMPOTENCY_KEY_REUSE`. No request with a duplicated key ever surfaces as a
  bare sequence conflict.
* **Optimistic concurrency** -- a decision is written at
  `expected_review_seq + 1`. The `(claim_id, seq)` unique constraint means two
  reviewers with *different* keys racing on the same `expected_review_seq`
  produce exactly one success and one 409.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import ConflictError, IdempotencyKeyReuseError, NotFoundError
from app.models import Claim, ReviewDecision
from app.schemas.review import ReviewCreate


def create_review(
    db: Session, claim_id: int, payload: ReviewCreate, idempotency_key: str
) -> ReviewDecision:
    claim = db.get(Claim, claim_id)
    if claim is None:
        raise NotFoundError(f"Claim {claim_id} not found.", details={"claimId": claim_id})

    target_seq = payload.expected_review_seq + 1

    # Fast path for sequential retries: if this key already recorded a decision
    # for this claim, replay it (or reject a mismatched body). Concurrent
    # duplicates that slip past this check are still caught atomically below.
    existing = _find_by_key(db, claim_id, idempotency_key)
    if existing is not None:
        return _replay_or_reuse(existing, payload, target_seq, idempotency_key)

    decision = ReviewDecision(
        claim_id=claim_id,
        seq=target_seq,
        verdict=payload.verdict,
        rationale=payload.rationale,
        reviewer=payload.reviewer,
        idempotency_key=idempotency_key,
    )
    db.add(decision)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        # Either unique constraint may have fired, and Postgres reports only
        # one -- non-deterministically -- when a same-key insert collides on
        # BOTH seq and idempotency_key at once. So we do not parse which
        # constraint it was. Instead we re-read by idempotency key: after the
        # winner commits, the loser's blocked insert releases and any prior
        # same-key row is now visible.
        prior = _find_by_key(db, claim_id, idempotency_key)
        if prior is not None:
            # Same-key race: replay the winner's decision (identical body) or
            # report reuse (differing body) -- never a bare seq conflict.
            return _replay_or_reuse(prior, payload, target_seq, idempotency_key)

        # No same-key row exists, so this was a genuine sequence collision with
        # a *different* key targeting the same seq.
        raise ConflictError(
            "Review sequence conflict: the claim was already reviewed at this "
            "sequence. Re-read the current review sequence and retry.",
            details={
                "expectedReviewSeq": payload.expected_review_seq,
                "attemptedSeq": target_seq,
            },
        ) from exc

    db.refresh(decision)
    return decision


def _find_by_key(
    db: Session, claim_id: int, idempotency_key: str
) -> ReviewDecision | None:
    return db.scalar(
        select(ReviewDecision).where(
            ReviewDecision.claim_id == claim_id,
            ReviewDecision.idempotency_key == idempotency_key,
        )
    )


def _replay_or_reuse(
    stored: ReviewDecision,
    payload: ReviewCreate,
    target_seq: int,
    idempotency_key: str,
) -> ReviewDecision:
    """Return the stored decision if the request matches; else reject reuse.

    The request body is (verdict, rationale, reviewer, expectedReviewSeq); the
    stored decision captures the first three plus `seq` (== expectedReviewSeq+1
    at write time), so comparing `target_seq` to `stored.seq` is equivalent to
    comparing the expected sequences.
    """
    if (
        stored.verdict == payload.verdict
        and stored.rationale == payload.rationale
        and stored.reviewer == payload.reviewer
        and stored.seq == target_seq
    ):
        return stored
    raise IdempotencyKeyReuseError(
        "Idempotency-Key was already used for this claim with a different "
        "request body.",
        details={"idempotencyKey": idempotency_key, "claimId": stored.claim_id},
    )


def list_reviews(db: Session, claim_id: int) -> list[ReviewDecision]:
    claim = db.get(Claim, claim_id)
    if claim is None:
        raise NotFoundError(f"Claim {claim_id} not found.", details={"claimId": claim_id})
    return list(
        db.scalars(
            select(ReviewDecision)
            .where(ReviewDecision.claim_id == claim_id)
            .order_by(ReviewDecision.seq.asc())
        )
    )
