"""Schemas for Claim and EvidenceLink resources."""
from __future__ import annotations

from datetime import datetime

from pydantic import Field

from app.models.enums import ClaimStatus, EvidenceStatus
from app.schemas.common import CamelModel


class EvidenceLinkCreate(CamelModel):
    """Evidence submitted with a claim.

    `source_sha256` is the hash the submitter observed for the cited block at
    submission time; it is stored verbatim and later compared against the live
    block hash to detect staleness.
    """

    edition_id: int
    source_block_id: int
    page_label: str = Field(min_length=1, max_length=128)
    block_index: int = Field(ge=0)
    char_start: int = Field(ge=0)
    char_end: int = Field(gt=0)
    source_sha256: str = Field(min_length=64, max_length=64)


class EvidenceLinkOut(CamelModel):
    id: int
    claim_id: int
    edition_id: int
    source_block_id: int
    page_label: str
    block_index: int
    char_start: int
    char_end: int
    source_sha256: str
    status: EvidenceStatus
    created_at: datetime


class ClaimCreate(CamelModel):
    work_id: int
    original_text: str = Field(min_length=1)
    submitted_by: str = Field(min_length=1, max_length=256)
    evidence: list[EvidenceLinkCreate] = Field(default_factory=list)


class ClaimOut(CamelModel):
    id: int
    work_id: int
    original_text: str
    submitted_by: str
    created_at: datetime
    status: ClaimStatus
    current_review_seq: int
    support_count: int
    evidence: list[EvidenceLinkOut] = Field(default_factory=list)
