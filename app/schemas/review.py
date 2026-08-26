"""Schemas for ReviewDecision resources."""
from __future__ import annotations

from datetime import datetime

from pydantic import Field

from app.models.enums import ReviewVerdict
from app.schemas.common import CamelModel


class ReviewCreate(CamelModel):
    """A reviewer verdict targeting a specific expected sequence.

    `expected_review_seq` is the sequence the reviewer believes is the current
    tip of the claim's decision log. The new decision is written at
    `expected_review_seq + 1`; if another reviewer already wrote that seq, the
    request fails with 409 (optimistic concurrency).
    """

    verdict: ReviewVerdict
    rationale: str = Field(min_length=1)
    reviewer: str = Field(min_length=1, max_length=256)
    expected_review_seq: int = Field(ge=0)


class ReviewOut(CamelModel):
    id: int
    claim_id: int
    seq: int
    verdict: ReviewVerdict
    rationale: str
    reviewer: str
    idempotency_key: str
    created_at: datetime
