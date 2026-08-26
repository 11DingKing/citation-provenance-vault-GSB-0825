import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import NotFoundError, ValidationError
from app.models import Claim, Edition, EvidenceLink, SourceBlock, Work
from app.models.enums import EvidenceStatus
from app.schemas import ClaimCreate, EvidenceLinkCreate
from app.services import source_block_service


def _attach_evidence(
    db: Session, claim: Claim, links: list[EvidenceLinkCreate]
) -> list[EvidenceLink]:
    created: list[EvidenceLink] = []
    for link in links:
        block = source_block_service.find_source_block(
            db, link.edition_id, link.page_number, link.block_seq
        )
        if block is None:
            raise ValidationError(
                "SOURCE_BLOCK_NOT_FOUND",
                "No source block exists for the given edition, page, and block sequence",
                {
                    "editionId": str(link.edition_id),
                    "pageNumber": link.page_number,
                    "blockSeq": link.block_seq,
                },
            )
        source_block_service.validate_char_range(block, link.char_start, link.char_end)
        ev = EvidenceLink(
            id=uuid.uuid4(),
            claim_id=claim.id,
            edition_id=link.edition_id,
            page_number=link.page_number,
            block_seq=link.block_seq,
            char_start=link.char_start,
            char_end=link.char_end,
            source_sha256_at_submission=block.sha256,
            status=EvidenceStatus.ACTIVE,
            created_at=datetime.now(timezone.utc),
        )
        db.add(ev)
        created.append(ev)
    return created


def create_claim(db: Session, data: ClaimCreate) -> Claim:
    if db.get(Work, data.work_id) is None:
        raise NotFoundError("Work", data.work_id)

    claim = Claim(
        id=uuid.uuid4(),
        work_id=data.work_id,
        submitter_statement=data.submitter_statement,
        claimant=data.claimant,
        current_review_seq=0,
        current_conclusion=None,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.add(claim)
    db.flush()
    _attach_evidence(db, claim, data.evidence_links)
    db.flush()
    return claim


def get_claim(db: Session, claim_id: uuid.UUID) -> Claim | None:
    return db.get(Claim, claim_id)


def add_evidence_link(
    db: Session, claim_id: uuid.UUID, link: EvidenceLinkCreate
) -> EvidenceLink:
    claim = db.get(Claim, claim_id)
    if claim is None:
        raise NotFoundError("Claim", claim_id)
    evs = _attach_evidence(db, claim, [link])
    claim.updated_at = datetime.now(timezone.utc)
    db.flush()
    return evs[0]


def _active_count_subquery():
    return (
        select(func.count())
        .select_from(EvidenceLink)
        .where(
            EvidenceLink.claim_id == Claim.id,
            EvidenceLink.status == EvidenceStatus.ACTIVE,
        )
        .correlate(Claim)
        .scalar_subquery()
        .label("active_evidence_count")
    )


def _stale_count_subquery():
    return (
        select(func.count())
        .select_from(EvidenceLink)
        .where(
            EvidenceLink.claim_id == Claim.id,
            EvidenceLink.status == EvidenceStatus.STALE,
        )
        .correlate(Claim)
        .scalar_subquery()
        .label("stale_evidence_count")
    )


def _edition_year_subquery():
    return (
        select(func.min(Edition.edition_year))
        .join(EvidenceLink, EvidenceLink.edition_id == Edition.id)
        .where(EvidenceLink.claim_id == Claim.id)
        .correlate(Claim)
        .scalar_subquery()
        .label("sort_edition_year")
    )


def list_claims_for_work(
    db: Session, work_id: uuid.UUID, limit: int, offset: int
) -> tuple[list[Claim], int]:
    if db.get(Work, work_id) is None:
        raise NotFoundError("Work", work_id)

    total = db.scalar(select(func.count()).select_from(Claim).where(Claim.work_id == work_id)) or 0

    sort_edition_year = _edition_year_subquery()
    stmt = (
        select(Claim, sort_edition_year)
        .join(Work, Work.id == Claim.work_id)
        .where(Claim.work_id == work_id)
        .order_by(
            Work.normalized_title.asc(),
            sort_edition_year.asc().nulls_last(),
            Claim.id.asc(),
        )
        .limit(limit)
        .offset(offset)
    )
    rows = db.execute(stmt).all()
    claims = [row[0] for row in rows]
    return claims, total
