import uuid

from fastapi import APIRouter, Depends, Header, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.errors import ValidationError
from app.schemas import ReviewCreate, ReviewRead
from app.services import review_service

router = APIRouter(tags=["reviews"])


@router.post("/claims/{claim_id}/reviews", response_model=ReviewRead)
def create_review(
    claim_id: uuid.UUID,
    data: ReviewCreate,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
) -> ReviewRead:
    if not idempotency_key or not idempotency_key.strip():
        raise ValidationError(
            "MISSING_IDEMPOTENCY_KEY",
            "Idempotency-Key header is required for review decisions",
        )
    review, created = review_service.create_review(
        db, claim_id, data, idempotency_key.strip()
    )
    response.status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
    db.commit()
    db.refresh(review)
    return ReviewRead.model_validate(review)


@router.get("/claims/{claim_id}/reviews", response_model=list[ReviewRead])
def list_reviews(claim_id: uuid.UUID, db: Session = Depends(get_db)) -> list[ReviewRead]:
    reviews = review_service.list_reviews(db, claim_id)
    return [ReviewRead.model_validate(r) for r in reviews]
