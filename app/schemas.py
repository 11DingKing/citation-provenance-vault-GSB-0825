from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class OrmModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- Works / Editions / Blocks ----------

class WorkCreate(BaseModel):
    title: str = Field(min_length=1)
    normalizedTitle: str | None = None


class WorkOut(OrmModel):
    id: int
    title: str
    normalizedTitle: str = Field(validation_alias="normalized_title")
    createdAt: datetime = Field(validation_alias="created_at")


class EditionCreate(BaseModel):
    workId: int
    editionYear: int | None = None
    label: str = Field(min_length=1)


class EditionOut(OrmModel):
    id: int
    workId: int = Field(validation_alias="work_id")
    editionYear: int | None = Field(validation_alias="edition_year")
    label: str
    createdAt: datetime = Field(validation_alias="created_at")


class BlockCreate(BaseModel):
    pageNo: int = Field(ge=0)
    blockIndex: int = Field(ge=0)
    text: str = Field(min_length=1)


class BlockUpdate(BaseModel):
    pageNo: int = Field(ge=0)
    blockIndex: int = Field(ge=0)
    text: str = Field(min_length=1)


class BlockOut(OrmModel):
    id: int
    editionId: int = Field(validation_alias="edition_id")
    pageNo: int = Field(validation_alias="page_no")
    blockIndex: int = Field(validation_alias="block_index")
    text: str
    sha256: str
    updatedAt: datetime = Field(validation_alias="updated_at")


class BlockUpdateOut(BaseModel):
    block: BlockOut
    staleMarked: int


# ---------- Claims / Evidence / Reviews ----------

class ClaimCreate(BaseModel):
    workId: int
    submitter: str = Field(min_length=1)
    # 提交者给出的原句；服务端原样存储，不做任何改写或外部补全。
    originalSentence: str = Field(min_length=1)


class EvidenceCreate(BaseModel):
    editionId: int
    pageNo: int = Field(ge=0)
    blockIndex: int = Field(ge=0)
    charStart: int = Field(ge=0)
    charEnd: int = Field(ge=0)
    sourceSha256: str = Field(min_length=64, max_length=64)


class EvidenceOut(OrmModel):
    id: int
    claimId: int = Field(validation_alias="claim_id")
    editionId: int = Field(validation_alias="edition_id")
    pageNo: int = Field(validation_alias="page_no")
    blockIndex: int = Field(validation_alias="block_index")
    charStart: int = Field(validation_alias="char_start")
    charEnd: int = Field(validation_alias="char_end")
    sourceSha256: str = Field(validation_alias="source_sha256")
    excerpt: str
    status: Literal["ACTIVE", "STALE"]
    createdAt: datetime = Field(validation_alias="created_at")


class ReviewCreate(BaseModel):
    verdict: Literal["SUPPORTED", "CONTRADICTED", "INSUFFICIENT"]
    reviewer: str = Field(min_length=1)
    rationale: str | None = None
    expectedReviewSeq: int = Field(ge=0)


class ReviewOut(OrmModel):
    id: int
    claimId: int = Field(validation_alias="claim_id")
    seq: int
    verdict: Literal["SUPPORTED", "CONTRADICTED", "INSUFFICIENT"]
    reviewer: str
    rationale: str | None
    idempotencyKey: str = Field(validation_alias="idempotency_key")
    createdAt: datetime = Field(validation_alias="created_at")


class ClaimSummary(BaseModel):
    claimId: int
    workId: int
    normalizedTitle: str
    editionYear: int | None
    submitter: str
    originalSentence: str
    currentVerdict: Literal["SUPPORTED", "CONTRADICTED", "INSUFFICIENT"] | None
    currentReviewSeq: int
    activeEvidence: int
    staleEvidence: int
    createdAt: datetime


class ClaimDetail(BaseModel):
    claimId: int
    workId: int
    submitter: str
    originalSentence: str
    currentVerdict: Literal["SUPPORTED", "CONTRADICTED", "INSUFFICIENT"] | None
    currentReviewSeq: int
    activeEvidence: int
    staleEvidence: int
    createdAt: datetime
    evidence: list[EvidenceOut]
    reviews: list[ReviewOut]


class Page(BaseModel):
    items: list[ClaimSummary]
    total: int
    limit: int
    offset: int
