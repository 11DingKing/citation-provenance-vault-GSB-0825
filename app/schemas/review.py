import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import Conclusion


class ReviewCreate(BaseModel):
    reviewer_id: str = Field(min_length=1, max_length=512)
    conclusion: Conclusion
    rationale: str | None = Field(default=None)
    expected_review_seq: int = Field(ge=0)


class ReviewRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    claim_id: uuid.UUID
    review_seq: int
    reviewer_id: str
    conclusion: Conclusion
    rationale: str | None
    idempotency_key: str
    created_at: datetime
