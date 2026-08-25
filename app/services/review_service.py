import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import ConflictError, NotFoundError
from app.models import Claim, ReviewDecision
from app.schemas import ReviewCreate


def _get_existing_by_idempotency_key(
    db: Session, idempotency_key: str
) -> ReviewDecision | None:
    return db.scalar(
        select(ReviewDecision).where(ReviewDecision.idempotency_key == idempotency_key)
    )


def create_review(
    db: Session,
    claim_id: uuid.UUID,
    data: ReviewCreate,
    idempotency_key: str,
) -> tuple[ReviewDecision, bool]:
    claim = db.scalar(
        select(Claim).where(Claim.id == claim_id).with_for_update()
    )
    if claim is None:
        raise NotFoundError("Claim", claim_id)

    existing = _get_existing_by_idempotency_key(db, idempotency_key)
    if existing is not None:
        if existing.claim_id != claim_id:
            raise ConflictError(
                "IDEMPOTENCY_KEY_CLAIM_MISMATCH",
                "Idempotency key was already used for a different claim",
                {"idempotencyKey": idempotency_key, "existingClaimId": str(existing.claim_id)},
            )
        return existing, False

    if claim.current_review_seq != data.expected_review_seq:
        raise ConflictError(
            "REVIEW_SEQ_CONFLICT",
            f"Expected review_seq {data.expected_review_seq} but current is {claim.current_review_seq}",
            {
                "expectedReviewSeq": data.expected_review_seq,
                "currentReviewSeq": claim.current_review_seq,
            },
        )

    new_seq = claim.current_review_seq + 1
    review = ReviewDecision(
        id=uuid.uuid4(),
        claim_id=claim.id,
        review_seq=new_seq,
        reviewer_id=data.reviewer_id,
        conclusion=data.conclusion.value,
        rationale=data.rationale,
        idempotency_key=idempotency_key,
        created_at=datetime.now(timezone.utc),
    )
    db.add(review)
    claim.current_review_seq = new_seq
    claim.current_conclusion = data.conclusion.value
    claim.updated_at = datetime.now(timezone.utc)
    db.flush()
    return review, True


def list_reviews(db: Session, claim_id: uuid.UUID) -> list[ReviewDecision]:
    claim = db.get(Claim, claim_id)
    if claim is None:
        raise NotFoundError("Claim", claim_id)
    return list(
        db.scalars(
            select(ReviewDecision)
            .where(ReviewDecision.claim_id == claim_id)
            .order_by(ReviewDecision.review_seq.asc())
        ).all()
    )
