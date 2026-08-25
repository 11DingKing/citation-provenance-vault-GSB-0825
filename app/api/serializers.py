from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Claim, EvidenceLink, SourceBlock
from app.models.enums import EvidenceStatus
from app.schemas import (
    ClaimRead,
    ClaimSummary,
    EvidenceLinkRead,
)


def _current_source_hash(db: Session, link: EvidenceLink) -> str | None:
    block = db.scalar(
        select(SourceBlock).where(
            SourceBlock.edition_id == link.edition_id,
            SourceBlock.page_number == link.page_number,
            SourceBlock.block_seq == link.block_seq,
        )
    )
    return block.sha256 if block else None


def serialize_evidence_link(db: Session, link: EvidenceLink) -> EvidenceLinkRead:
    current_hash = _current_source_hash(db, link)
    return EvidenceLinkRead(
        id=link.id,
        claim_id=link.claim_id,
        edition_id=link.edition_id,
        page_number=link.page_number,
        block_seq=link.block_seq,
        char_start=link.char_start,
        char_end=link.char_end,
        source_sha256_at_submission=link.source_sha256_at_submission,
        current_source_sha256=current_hash,
        status=link.status,
        created_at=link.created_at,
    )


def _counts(links: list[EvidenceLink]) -> tuple[int, int]:
    active = sum(1 for l in links if l.status == EvidenceStatus.ACTIVE)
    stale = sum(1 for l in links if l.status == EvidenceStatus.STALE)
    return active, stale


def serialize_claim(db: Session, claim: Claim) -> ClaimRead:
    links = list(claim.evidence_links)
    active, stale = _counts(links)
    return ClaimRead(
        id=claim.id,
        work_id=claim.work_id,
        submitter_statement=claim.submitter_statement,
        claimant=claim.claimant,
        current_review_seq=claim.current_review_seq,
        current_conclusion=claim.current_conclusion,
        active_evidence_count=active,
        stale_evidence_count=stale,
        evidence_links=[serialize_evidence_link(db, l) for l in links],
        created_at=claim.created_at,
        updated_at=claim.updated_at,
    )


def serialize_claim_summary(claim: Claim) -> ClaimSummary:
    links = list(claim.evidence_links)
    active, stale = _counts(links)
    return ClaimSummary(
        id=claim.id,
        work_id=claim.work_id,
        submitter_statement=claim.submitter_statement,
        claimant=claim.claimant,
        current_review_seq=claim.current_review_seq,
        current_conclusion=claim.current_conclusion,
        active_evidence_count=active,
        stale_evidence_count=stale,
        created_at=claim.created_at,
    )
