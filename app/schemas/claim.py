import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import Conclusion, EvidenceStatus


class EvidenceLinkCreate(BaseModel):
    edition_id: uuid.UUID
    page_number: int = Field(ge=0)
    block_seq: int = Field(ge=0)
    char_start: int = Field(ge=0)
    char_end: int = Field(ge=1)


class EvidenceLinkRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    claim_id: uuid.UUID
    edition_id: uuid.UUID
    page_number: int
    block_seq: int
    char_start: int
    char_end: int
    source_sha256_at_submission: str
    current_source_sha256: str | None = None
    status: EvidenceStatus
    created_at: datetime


class ClaimCreate(BaseModel):
    work_id: uuid.UUID
    submitter_statement: str = Field(min_length=1)
    claimant: str | None = Field(default=None, max_length=512)
    evidence_links: list[EvidenceLinkCreate] = Field(default_factory=list)


class ClaimRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    work_id: uuid.UUID
    submitter_statement: str
    claimant: str | None
    current_review_seq: int
    current_conclusion: Conclusion | None
    active_evidence_count: int
    stale_evidence_count: int
    evidence_links: list[EvidenceLinkRead]
    created_at: datetime
    updated_at: datetime


class ClaimSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    work_id: uuid.UUID
    submitter_statement: str
    claimant: str | None
    current_review_seq: int
    current_conclusion: Conclusion | None
    active_evidence_count: int
    stale_evidence_count: int
    created_at: datetime
