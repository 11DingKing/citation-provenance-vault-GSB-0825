"""Review service: append-only decisions with idempotency and concurrency.

Two guarantees:

* **Idempotency** -- a repeated request carrying the same `Idempotency-Key`
  for a claim returns the previously-recorded decision instead of writing a
  second one.
* **Optimistic concurrency** -- a decision is written at
  `expected_review_seq + 1`. The `(claim_id, seq)` unique constraint means two
  reviewers racing on the same `expected_review_seq` produce exactly one
  success and one 409.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import ConflictError, NotFoundError
from app.models import Claim, ReviewDecision
from app.schemas.review import ReviewCreate


def create_review(
    db: Session, claim_id: int, payload: ReviewCreate, idempotency_key: str
) -> ReviewDecision:
    claim = db.get(Claim, claim_id)
    if claim is None:
        raise NotFoundError(f"Claim {claim_id} not found.", details={"claimId": claim_id})

    # Idempotency: if this key was already used for this claim, return the
    # stored decision verbatim (a safe retry, not a new verdict).
    existing = db.scalar(
        select(ReviewDecision).where(
            ReviewDecision.claim_id == claim_id,
            ReviewDecision.idempotency_key == idempotency_key,
        )
    )
    if existing is not None:
        return existing

    target_seq = payload.expected_review_seq + 1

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
        # Distinguish the two unique constraints we might have violated.
        if _violates(exc, "uq_review_claim_idempotency"):
            # A concurrent request with the same key won the race; return it.
            prior = db.scalar(
                select(ReviewDecision).where(
                    ReviewDecision.claim_id == claim_id,
                    ReviewDecision.idempotency_key == idempotency_key,
                )
            )
            if prior is not None:
                return prior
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


def _violates(exc: IntegrityError, constraint_name: str) -> bool:
    return constraint_name in str(getattr(exc, "orig", exc))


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
