from fastapi import APIRouter, Depends, Header, Query, Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import get_db
from ..errors import ApiError, not_found
from ..models import (
    Claim,
    Edition,
    EvidenceLink,
    EvidenceStatus,
    ReviewDecision,
    ReviewVerdict,
    SourceBlock,
    Work,
)
from ..schemas import (
    ClaimCreate,
    ClaimDetail,
    ClaimSummary,
    EvidenceCreate,
    EvidenceOut,
    Page,
    ReviewCreate,
    ReviewOut,
)

router = APIRouter(tags=["claims"])


def _latest_review_subqueries():
    latest_seq = (
        select(func.max(ReviewDecision.seq))
        .where(ReviewDecision.claim_id == Claim.id)
        .correlate(Claim)
        .scalar_subquery()
    )
    latest_verdict = (
        select(ReviewDecision.verdict)
        .where(ReviewDecision.claim_id == Claim.id)
        .order_by(ReviewDecision.seq.desc())
        .limit(1)
        .correlate(Claim)
        .scalar_subquery()
    )
    return latest_seq, latest_verdict


def _evidence_counts(db: Session, claim_id: int) -> tuple[int, int]:
    rows = db.execute(
        select(EvidenceLink.status, func.count())
        .where(EvidenceLink.claim_id == claim_id)
        .group_by(EvidenceLink.status)
    ).all()
    counts = {status: n for status, n in rows}
    return (
        counts.get(EvidenceStatus.ACTIVE, 0),
        counts.get(EvidenceStatus.STALE, 0),
    )


def _current_review(db: Session, claim_id: int) -> ReviewDecision | None:
    return db.scalar(
        select(ReviewDecision)
        .where(ReviewDecision.claim_id == claim_id)
        .order_by(ReviewDecision.seq.desc())
        .limit(1)
    )


def _claim_detail(db: Session, claim: Claim) -> ClaimDetail:
    active, stale = _evidence_counts(db, claim.id)
    current = _current_review(db, claim.id)
    evidence = list(db.scalars(
        select(EvidenceLink).where(EvidenceLink.claim_id == claim.id).order_by(EvidenceLink.id)
    ))
    reviews = list(db.scalars(
        select(ReviewDecision).where(ReviewDecision.claim_id == claim.id).order_by(ReviewDecision.seq)
    ))
    return ClaimDetail(
        claimId=claim.id,
        workId=claim.work_id,
        submitter=claim.submitter,
        originalSentence=claim.original_sentence,
        currentVerdict=current.verdict.value if current else None,
        currentReviewSeq=current.seq if current else 0,
        activeEvidence=active,
        staleEvidence=stale,
        createdAt=claim.created_at,
        evidence=[EvidenceOut.model_validate(e) for e in evidence],
        reviews=[ReviewOut.model_validate(r) for r in reviews],
    )


@router.post("/claims", response_model=ClaimDetail, status_code=201)
def create_claim(payload: ClaimCreate, db: Session = Depends(get_db)):
    if db.get(Work, payload.workId) is None:
        raise not_found("work", payload.workId)
    # 原句原样保存；本服务不调用任何外部 AI，也不补充或改写内容。
    claim = Claim(
        work_id=payload.workId,
        submitter=payload.submitter,
        original_sentence=payload.originalSentence,
    )
    db.add(claim)
    db.commit()
    db.refresh(claim)
    return _claim_detail(db, claim)


@router.get("/claims/{claim_id}", response_model=ClaimDetail)
def get_claim(claim_id: int, db: Session = Depends(get_db)):
    claim = db.get(Claim, claim_id)
    if claim is None:
        raise not_found("claim", claim_id)
    return _claim_detail(db, claim)


@router.get("/claims", response_model=Page)
def search_claims(
    workId: int | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    edition_year = (
        select(func.min(Edition.edition_year))
        .join(EvidenceLink, EvidenceLink.edition_id == Edition.id)
        .where(EvidenceLink.claim_id == Claim.id)
        .correlate(Claim)
        .scalar_subquery()
    )
    latest_seq, latest_verdict = _latest_review_subqueries()
    active_count = (
        select(func.count())
        .where(EvidenceLink.claim_id == Claim.id, EvidenceLink.status == EvidenceStatus.ACTIVE)
        .correlate(Claim)
        .scalar_subquery()
    )
    stale_count = (
        select(func.count())
        .where(EvidenceLink.claim_id == Claim.id, EvidenceLink.status == EvidenceStatus.STALE)
        .correlate(Claim)
        .scalar_subquery()
    )

    base = (
        select(
            Claim.id.label("claim_id"),
            Claim.work_id,
            Work.normalized_title,
            edition_year.label("edition_year"),
            Claim.submitter,
            Claim.original_sentence,
            latest_verdict.label("current_verdict"),
            func.coalesce(latest_seq, 0).label("current_seq"),
            func.coalesce(active_count, 0).label("active_count"),
            func.coalesce(stale_count, 0).label("stale_count"),
            Claim.created_at,
        )
        .join(Work, Work.id == Claim.work_id)
    )
    if workId is not None:
        base = base.where(Claim.work_id == workId)

    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    # 固定排序：normalizedTitle ASC, editionYear ASC NULLS LAST, claimId ASC
    rows = db.execute(
        base.order_by(
            Work.normalized_title.asc(),
            edition_year.asc().nulls_last(),
            Claim.id.asc(),
        ).limit(limit).offset(offset)
    ).all()

    items = [
        ClaimSummary(
            claimId=r.claim_id,
            workId=r.work_id,
            normalizedTitle=r.normalized_title,
            editionYear=r.edition_year,
            submitter=r.submitter,
            originalSentence=r.original_sentence,
            currentVerdict=r.current_verdict.value if r.current_verdict else None,
            currentReviewSeq=r.current_seq,
            activeEvidence=r.active_count,
            staleEvidence=r.stale_count,
            createdAt=r.created_at,
        )
        for r in rows
    ]
    return Page(items=items, total=total, limit=limit, offset=offset)


@router.post("/claims/{claim_id}/evidence", response_model=EvidenceOut, status_code=201)
def add_evidence(claim_id: int, payload: EvidenceCreate, db: Session = Depends(get_db)):
    if db.get(Claim, claim_id) is None:
        raise not_found("claim", claim_id)
    block = db.scalar(
        select(SourceBlock).where(
            SourceBlock.edition_id == payload.editionId,
            SourceBlock.page_no == payload.pageNo,
            SourceBlock.block_index == payload.blockIndex,
        )
    )
    if block is None:
        raise not_found("source_block", f"{payload.editionId}/{payload.pageNo}/{payload.blockIndex}")
    if payload.charEnd < payload.charStart or payload.charEnd > len(block.text):
        raise ApiError(422, "VALIDATION_ERROR", "character range out of bounds",
                       {"blockLength": len(block.text),
                        "charStart": payload.charStart, "charEnd": payload.charEnd})
    # 提交时哈希与当前块哈希一致才计为 ACTIVE；否则诚实记录为 STALE，绝不改写提交的哈希。
    status = EvidenceStatus.ACTIVE if block.sha256 == payload.sourceSha256 else EvidenceStatus.STALE
    link = EvidenceLink(
        claim_id=claim_id,
        edition_id=payload.editionId,
        page_no=payload.pageNo,
        block_index=payload.blockIndex,
        char_start=payload.charStart,
        char_end=payload.charEnd,
        source_sha256=payload.sourceSha256,
        excerpt=block.text[payload.charStart:payload.charEnd],
        status=status,
    )
    db.add(link)
    db.commit()
    db.refresh(link)
    return link


def _is_exact_replay(decision: ReviewDecision, payload: ReviewCreate) -> bool:
    """同一 Idempotency-Key 只有在四个字段完全一致时才允许重放。"""
    return (
        decision.verdict == ReviewVerdict(payload.verdict)
        and decision.reviewer == payload.reviewer
        and decision.rationale == payload.rationale
        # 首次请求落库后 seq = expectedReviewSeq + 1，据此校验 expectedReviewSeq
        and decision.seq == payload.expectedReviewSeq + 1
    )


def _idempotency_reuse_error(key: str) -> ApiError:
    return ApiError(
        409,
        "IDEMPOTENCY_KEY_REUSED",
        "Idempotency-Key was already used with a different review payload",
        {"idempotencyKey": key},
    )


@router.post("/claims/{claim_id}/reviews", response_model=ReviewOut, status_code=201)
def add_review(
    claim_id: int,
    payload: ReviewCreate,
    response: Response,
    db: Session = Depends(get_db),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    if not idempotency_key:
        raise ApiError(422, "VALIDATION_ERROR", "Idempotency-Key header is required")

    existing = db.scalar(
        select(ReviewDecision).where(ReviewDecision.idempotency_key == idempotency_key)
    )
    if existing is not None:
        if existing.claim_id != claim_id or not _is_exact_replay(existing, payload):
            raise _idempotency_reuse_error(idempotency_key)
        response.status_code = 200
        return existing

    claim = db.scalar(select(Claim).where(Claim.id == claim_id).with_for_update())
    if claim is None:
        raise not_found("claim", claim_id)

    current_seq = db.scalar(
        select(func.max(ReviewDecision.seq)).where(ReviewDecision.claim_id == claim_id)
    ) or 0
    if current_seq != payload.expectedReviewSeq:
        raise ApiError(409, "CONFLICT", "expectedReviewSeq does not match current review seq",
                       {"currentReviewSeq": current_seq,
                        "expectedReviewSeq": payload.expectedReviewSeq})

    decision = ReviewDecision(
        claim_id=claim_id,
        seq=current_seq + 1,
        verdict=ReviewVerdict(payload.verdict),
        reviewer=payload.reviewer,
        rationale=payload.rationale,
        idempotency_key=idempotency_key,
    )
    db.add(decision)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        winner = db.scalar(
            select(ReviewDecision).where(ReviewDecision.idempotency_key == idempotency_key)
        )
        if winner is not None:
            if winner.claim_id != claim_id or not _is_exact_replay(winner, payload):
                raise _idempotency_reuse_error(idempotency_key)
            response.status_code = 200
            return winner
        raise ApiError(409, "CONFLICT", "concurrent review detected; refetch and retry",
                       {"expectedReviewSeq": payload.expectedReviewSeq})
    db.refresh(decision)
    return decision
