"""Serializers turning ORM objects into API response schemas."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import Claim, Edition, EvidenceLink, ReviewDecision, SourceBlock, Work
from app.schemas.claim import ClaimOut, EvidenceLinkOut
from app.schemas.edition import EditionOut
from app.schemas.review import ReviewOut
from app.schemas.source_block import SourceBlockOut
from app.schemas.work import WorkOut
from app.services.claim_service import derive_claim_state


def work_out(work: Work) -> WorkOut:
    return WorkOut.model_validate(work)


def edition_out(edition: Edition) -> EditionOut:
    return EditionOut.model_validate(edition)


def source_block_out(block: SourceBlock) -> SourceBlockOut:
    return SourceBlockOut.model_validate(block)


def evidence_out(link: EvidenceLink) -> EvidenceLinkOut:
    return EvidenceLinkOut.model_validate(link)


def review_out(decision: ReviewDecision) -> ReviewOut:
    return ReviewOut.model_validate(decision)


def claim_out(db: Session, claim: Claim) -> ClaimOut:
    derived = derive_claim_state(db, claim)
    evidence = [
        evidence_out(link)
        for link in sorted(claim.evidence_links, key=lambda link_row: link_row.id)
    ]
    return ClaimOut(
        id=claim.id,
        work_id=claim.work_id,
        original_text=claim.original_text,
        submitted_by=claim.submitted_by,
        created_at=claim.created_at,
        status=derived.status,
        current_review_seq=derived.current_review_seq,
        support_count=derived.support_count,
        evidence=evidence,
    )
