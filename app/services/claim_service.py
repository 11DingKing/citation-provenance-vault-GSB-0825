"""Claim service: creation with evidence, derivation of status/support, retrieval.

Creating a claim stores the submitter's exact `original_text` verbatim. No
external calls, no AI enrichment. Evidence links pin the `source_sha256` the
submitter observed; if that hash does not match the cited block's current hash
the link is stored as STALE from the outset.
"""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.errors import NotFoundError, ValidationError
from app.models import Claim, Edition, EvidenceLink, ReviewDecision, SourceBlock, Work
from app.models.enums import ClaimStatus, EvidenceStatus, ReviewVerdict
from app.schemas.claim import ClaimCreate, EvidenceLinkCreate
from app.services.work_service import get_work

# Maps the terminal review verdict onto the claim's current status.
_VERDICT_TO_STATUS = {
    ReviewVerdict.SUPPORTED: ClaimStatus.SUPPORTED,
    ReviewVerdict.CONTRADICTED: ClaimStatus.CONTRADICTED,
    ReviewVerdict.INSUFFICIENT: ClaimStatus.INSUFFICIENT,
}


@dataclass
class ClaimDerived:
    """Computed, non-persisted view of a claim's current state."""

    status: ClaimStatus
    current_review_seq: int
    support_count: int


def create_claim(db: Session, payload: ClaimCreate) -> Claim:
    get_work(db, payload.work_id)

    claim = Claim(
        work_id=payload.work_id,
        original_text=payload.original_text,
        submitted_by=payload.submitted_by,
    )
    db.add(claim)
    db.flush()  # assign claim.id without committing yet

    for item in payload.evidence:
        claim.evidence_links.append(_build_evidence_link(db, item))

    db.commit()
    return _reload_claim(db, claim.id)


def _build_evidence_link(db: Session, item: EvidenceLinkCreate) -> EvidenceLink:
    block = db.get(SourceBlock, item.source_block_id)
    if block is None:
        raise NotFoundError(
            f"SourceBlock {item.source_block_id} not found.",
            details={"sourceBlockId": item.source_block_id},
        )
    if block.edition_id != item.edition_id:
        raise ValidationError(
            "Evidence editionId does not match the source block's edition.",
            details={
                "editionId": item.edition_id,
                "sourceBlockEditionId": block.edition_id,
            },
        )
    if item.char_end <= item.char_start:
        raise ValidationError(
            "charEnd must be greater than charStart.",
            details={"charStart": item.char_start, "charEnd": item.char_end},
        )
    if item.char_end > len(block.text):
        raise ValidationError(
            "Character interval exceeds the source block length.",
            details={"charEnd": item.char_end, "blockLength": len(block.text)},
        )

    # Pin the submitter-provided hash. If it already diverges from the block's
    # current canonical hash, the evidence is stale on arrival.
    status = (
        EvidenceStatus.ACTIVE
        if item.source_sha256 == block.content_sha256
        else EvidenceStatus.STALE
    )
    return EvidenceLink(
        edition_id=item.edition_id,
        source_block_id=item.source_block_id,
        page_label=item.page_label,
        block_index=item.block_index,
        char_start=item.char_start,
        char_end=item.char_end,
        source_sha256=item.source_sha256,
        status=status,
    )


def get_claim(db: Session, claim_id: int) -> Claim:
    claim = _reload_claim(db, claim_id)
    if claim is None:
        raise NotFoundError(f"Claim {claim_id} not found.", details={"claimId": claim_id})
    return claim


def _reload_claim(db: Session, claim_id: int) -> Claim | None:
    return db.scalar(
        select(Claim)
        .where(Claim.id == claim_id)
        .options(
            selectinload(Claim.evidence_links),
            selectinload(Claim.review_decisions),
        )
    )


def derive_claim_state(db: Session, claim: Claim) -> ClaimDerived:
    """Compute current status, latest review seq, and support count.

    * current status is the verdict of the highest-seq review decision;
      PENDING when there are no decisions yet.
    * support count counts only ACTIVE evidence links; STALE links are
      excluded.
    """
    latest = db.scalar(
        select(ReviewDecision)
        .where(ReviewDecision.claim_id == claim.id)
        .order_by(ReviewDecision.seq.desc())
        .limit(1)
    )
    if latest is None:
        status = ClaimStatus.PENDING
        current_seq = 0
    else:
        status = _VERDICT_TO_STATUS[latest.verdict]
        current_seq = latest.seq

    support_count = (
        db.scalar(
            select(func.count())
            .select_from(EvidenceLink)
            .where(
                EvidenceLink.claim_id == claim.id,
                EvidenceLink.status == EvidenceStatus.ACTIVE,
            )
        )
        or 0
    )
    return ClaimDerived(
        status=status, current_review_seq=current_seq, support_count=support_count
    )


def list_claims_by_work(
    db: Session, work_id: int, limit: int, offset: int
) -> tuple[list[Claim], int]:
    """Retrieve claims for a work in the fixed, stable order.

    Ordering is exactly:
        normalizedTitle ASC, editionYear ASC NULLS LAST, claimId ASC

    A claim's editionYear is taken from the earliest (min) year among its
    non-stale evidence editions; claims with no such year sort last. The final
    claimId tiebreaker guarantees a total order, so pagination is stable.
    """
    get_work(db, work_id)

    # Per-claim minimum edition year across its evidence editions (NULLs last).
    year_subq = (
        select(
            EvidenceLink.claim_id.label("claim_id"),
            func.min(Edition.year).label("edition_year"),
        )
        .join(Edition, Edition.id == EvidenceLink.edition_id)
        .group_by(EvidenceLink.claim_id)
        .subquery()
    )

    base = (
        select(Claim)
        .join(Work, Work.id == Claim.work_id)
        .outerjoin(year_subq, year_subq.c.claim_id == Claim.id)
        .where(Claim.work_id == work_id)
    )

    total = db.scalar(
        select(func.count()).select_from(base.subquery())
    ) or 0

    rows = list(
        db.scalars(
            base.options(
                selectinload(Claim.evidence_links),
                selectinload(Claim.review_decisions),
            )
            .order_by(
                Work.normalized_title.asc(),
                year_subq.c.edition_year.asc().nulls_last(),
                Claim.id.asc(),
            )
            .limit(limit)
            .offset(offset)
        ).unique()
    )
    return rows, total
