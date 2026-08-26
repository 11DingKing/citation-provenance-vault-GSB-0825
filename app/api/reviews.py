"""Review endpoints: submit an immutable decision and list a claim's log."""
from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api import serializers
from app.api.deps import idempotency_key
from app.database import get_db
from app.schemas.review import ReviewCreate, ReviewOut
from app.services import review_service

router = APIRouter(prefix="/claims/{claim_id}/reviews", tags=["reviews"])


@router.post("", response_model=ReviewOut, status_code=status.HTTP_201_CREATED)
def create_review(
    claim_id: int,
    payload: ReviewCreate,
    db: Session = Depends(get_db),
    key: str = Depends(idempotency_key),
) -> ReviewOut:
    """Record a review decision.

    Requires an `Idempotency-Key` header. Same-key retries (even concurrent)
    replay the first decision when the body matches, or return
    `IDEMPOTENCY_KEY_REUSE` when it differs. Different keys racing on the same
    `expectedReviewSeq` yield exactly one success and one 409.
    """
    decision = review_service.create_review(db, claim_id, payload, key)
    return serializers.review_out(decision)


@router.get("", response_model=list[ReviewOut])
def list_reviews(claim_id: int, db: Session = Depends(get_db)) -> list[ReviewOut]:
    return [serializers.review_out(d) for d in review_service.list_reviews(db, claim_id)]
