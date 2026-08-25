from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models import EvidenceStatus, Verdict


class WorkCreate(BaseModel):
    title: str = Field(min_length=1, max_length=500)


class WorkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    normalized_title: str
    created_at: datetime


class EditionCreate(BaseModel):
    edition_label: str = Field(min_length=1, max_length=500)
    edition_year: int | None = Field(default=None, ge=0, le=9999)


class EditionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    work_id: int
    edition_label: str
    edition_year: int | None
    created_at: datetime


class BlockCreate(BaseModel):
    page_label: str = Field(min_length=1, max_length=64)
    block_seq: int = Field(ge=1)
    text: str = Field(min_length=1)


class BlockUpdate(BaseModel):
    text: str = Field(min_length=1)


class BlockOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    edition_id: int
    page_label: str
    block_seq: int
    text: str
    sha256: str
    created_at: datetime
    updated_at: datetime


class BlockUpdateOut(BaseModel):
    block: BlockOut
    stale_links_marked: int


class ClaimCreate(BaseModel):
    work_id: int
    submitter: str = Field(min_length=1, max_length=200)
    quote_text: str = Field(min_length=1)


class EvidenceCreate(BaseModel):
    edition_id: int
    page_label: str = Field(min_length=1, max_length=64)
    block_seq: int = Field(ge=1)
    char_start: int = Field(ge=0)
    char_end: int = Field(ge=1)


class EvidenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    claim_id: int
    edition_id: int
    source_block_id: int
    page_label: str
    block_seq: int
    char_start: int
    char_end: int
    source_sha256: str
    status: EvidenceStatus
    created_at: datetime


class ReviewCreate(BaseModel):
    reviewer: str = Field(min_length=1, max_length=200)
    verdict: Verdict
    rationale: str | None = Field(default=None, max_length=5000)
    expected_review_seq: int = Field(ge=0)


class ReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    claim_id: int
    seq: int
    verdict: Verdict
    reviewer: str
    rationale: str | None
    idempotency_key: str
    created_at: datetime


class ClaimSummary(BaseModel):
    id: int
    work_id: int
    submitter: str
    quote_text: str
    created_at: datetime
    current_verdict: Verdict | None
    current_review_seq: int
    active_evidence_count: int
    stale_evidence_count: int


class ClaimOut(ClaimSummary):
    evidence: list[EvidenceOut]
    reviews: list[ReviewOut]


class ClaimsPage(BaseModel):
    items: list[ClaimSummary]
    total: int
    limit: int
    offset: int
