from fastapi import APIRouter, Depends, Header, Query, Response
from sqlalchemy import func, nullslast, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import models, schemas
from app.deps import get_db
from app.errors import ApiError

router = APIRouter(tags=["claims"])


def _get_claim_or_404(db: Session, claim_id: int) -> models.Claim:
    claim = db.get(models.Claim, claim_id)
    if claim is None:
        raise ApiError(404, "CLAIM_NOT_FOUND", f"主张 {claim_id} 不存在")
    return claim


def _verdict_subquery():
    return (
        select(models.ReviewDecision.verdict)
        .where(models.ReviewDecision.claim_id == models.Claim.id)
        .order_by(models.ReviewDecision.seq.desc())
        .limit(1)
        .scalar_subquery()
    )


def _seq_subquery():
    return (
        select(func.coalesce(func.max(models.ReviewDecision.seq), 0))
        .where(models.ReviewDecision.claim_id == models.Claim.id)
        .scalar_subquery()
    )


def _evidence_count_subquery(status: models.EvidenceStatus):
    return (
        select(func.count())
        .select_from(models.EvidenceLink)
        .where(
            models.EvidenceLink.claim_id == models.Claim.id,
            models.EvidenceLink.status == status,
        )
        .scalar_subquery()
    )


def _edition_year_subquery():
    return (
        select(func.min(models.Edition.edition_year))
        .join(
            models.EvidenceLink,
            models.EvidenceLink.edition_id == models.Edition.id,
        )
        .where(models.EvidenceLink.claim_id == models.Claim.id)
        .scalar_subquery()
    )


def _build_claim_out(db: Session, claim: models.Claim) -> schemas.ClaimOut:
    current_verdict = db.scalar(
        select(models.ReviewDecision.verdict)
        .where(models.ReviewDecision.claim_id == claim.id)
        .order_by(models.ReviewDecision.seq.desc())
        .limit(1)
    )
    current_seq = (
        db.scalar(
            select(func.coalesce(func.max(models.ReviewDecision.seq), 0)).where(
                models.ReviewDecision.claim_id == claim.id
            )
        )
        or 0
    )
    active_count = (
        db.scalar(
            select(func.count())
            .select_from(models.EvidenceLink)
            .where(
                models.EvidenceLink.claim_id == claim.id,
                models.EvidenceLink.status == models.EvidenceStatus.ACTIVE,
            )
        )
        or 0
    )
    stale_count = (
        db.scalar(
            select(func.count())
            .select_from(models.EvidenceLink)
            .where(
                models.EvidenceLink.claim_id == claim.id,
                models.EvidenceLink.status == models.EvidenceStatus.STALE,
            )
        )
        or 0
    )
    evidence = (
        db.query(models.EvidenceLink)
        .filter(models.EvidenceLink.claim_id == claim.id)
        .order_by(models.EvidenceLink.id.asc())
        .all()
    )
    reviews = (
        db.query(models.ReviewDecision)
        .filter(models.ReviewDecision.claim_id == claim.id)
        .order_by(models.ReviewDecision.seq.desc())
        .all()
    )
    return schemas.ClaimOut(
        id=claim.id,
        work_id=claim.work_id,
        submitter=claim.submitter,
        quote_text=claim.quote_text,
        created_at=claim.created_at,
        current_verdict=current_verdict,
        current_review_seq=current_seq,
        active_evidence_count=active_count,
        stale_evidence_count=stale_count,
        evidence=evidence,
        reviews=reviews,
    )


@router.post("/claims", response_model=schemas.ClaimOut, status_code=201)
def create_claim(
    body: schemas.ClaimCreate, db: Session = Depends(get_db)
) -> schemas.ClaimOut:
    work = db.get(models.Work, body.work_id)
    if work is None:
        raise ApiError(404, "WORK_NOT_FOUND", f"作品 {body.work_id} 不存在")
    claim = models.Claim(
        work_id=body.work_id,
        submitter=body.submitter,
        quote_text=body.quote_text,
    )
    db.add(claim)
    db.commit()
    db.refresh(claim)
    return _build_claim_out(db, claim)


@router.get("/claims", response_model=schemas.ClaimsPage)
def list_claims(
    work_id: int | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> schemas.ClaimsPage:
    return _query_claims(db, work_id=work_id, limit=limit, offset=offset)


@router.get(
    "/works/{work_id}/claims",
    response_model=schemas.ClaimsPage,
)
def list_claims_for_work(
    work_id: int,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> schemas.ClaimsPage:
    work = db.get(models.Work, work_id)
    if work is None:
        raise ApiError(404, "WORK_NOT_FOUND", f"作品 {work_id} 不存在")
    return _query_claims(db, work_id=work_id, limit=limit, offset=offset)


def _query_claims(
    db: Session,
    work_id: int | None,
    limit: int,
    offset: int,
) -> schemas.ClaimsPage:
    year_expr = _edition_year_subquery()
    filters = []
    if work_id is not None:
        filters.append(models.Claim.work_id == work_id)

    count_stmt = (
        select(func.count())
        .select_from(
            select(models.Claim.id)
            .join(models.Work, models.Work.id == models.Claim.work_id)
            .where(*filters)
            .subquery()
        )
    )
    total = db.scalar(count_stmt) or 0

    stmt = (
        select(
            models.Claim,
            year_expr.label("sort_year"),
            _verdict_subquery().label("current_verdict"),
            _seq_subquery().label("current_review_seq"),
            _evidence_count_subquery(models.EvidenceStatus.ACTIVE).label(
                "active_evidence_count"
            ),
            _evidence_count_subquery(models.EvidenceStatus.STALE).label(
                "stale_evidence_count"
            ),
        )
        .join(models.Work, models.Work.id == models.Claim.work_id)
        .where(*filters)
        .order_by(
            models.Work.normalized_title.asc(),
            nullslast(year_expr.asc()),
            models.Claim.id.asc(),
        )
        .limit(limit)
        .offset(offset)
    )
    rows = db.execute(stmt).all()

    items = [
        schemas.ClaimSummary(
            id=row.Claim.id,
            work_id=row.Claim.work_id,
            submitter=row.Claim.submitter,
            quote_text=row.Claim.quote_text,
            created_at=row.Claim.created_at,
            current_verdict=row.current_verdict,
            current_review_seq=row.current_review_seq or 0,
            active_evidence_count=row.active_evidence_count or 0,
            stale_evidence_count=row.stale_evidence_count or 0,
        )
        for row in rows
    ]
    return schemas.ClaimsPage(items=items, total=total, limit=limit, offset=offset)


@router.get("/claims/{claim_id}", response_model=schemas.ClaimOut)
def get_claim(
    claim_id: int, db: Session = Depends(get_db)
) -> schemas.ClaimOut:
    claim = _get_claim_or_404(db, claim_id)
    return _build_claim_out(db, claim)


@router.post(
    "/claims/{claim_id}/evidence",
    response_model=schemas.EvidenceOut,
    status_code=201,
)
def add_evidence(
    claim_id: int,
    body: schemas.EvidenceCreate,
    db: Session = Depends(get_db),
) -> models.EvidenceLink:
    _get_claim_or_404(db, claim_id)
    edition = db.get(models.Edition, body.edition_id)
    if edition is None:
        raise ApiError(404, "EDITION_NOT_FOUND", f"版本 {body.edition_id} 不存在")
    block = (
        db.query(models.SourceBlock)
        .filter(
            models.SourceBlock.edition_id == body.edition_id,
            models.SourceBlock.page_label == body.page_label,
            models.SourceBlock.block_seq == body.block_seq,
        )
        .one_or_none()
    )
    if block is None:
        raise ApiError(
            404,
            "SOURCE_BLOCK_NOT_FOUND",
            "未找到指定版本/页码/块序号的文本块",
            {
                "editionId": body.edition_id,
                "pageLabel": body.page_label,
                "blockSeq": body.block_seq,
            },
        )
    if (
        body.char_start < 0
        or body.char_end <= body.char_start
        or body.char_end > len(block.text)
    ):
        raise ApiError(
            422,
            "INVALID_CHAR_RANGE",
            "字符区间必须满足 0 <= char_start < char_end <= 块文本长度",
            {
                "charStart": body.char_start,
                "charEnd": body.char_end,
                "blockTextLength": len(block.text),
            },
        )
    link = models.EvidenceLink(
        claim_id=claim_id,
        edition_id=body.edition_id,
        source_block_id=block.id,
        page_label=body.page_label,
        block_seq=body.block_seq,
        char_start=body.char_start,
        char_end=body.char_end,
        source_sha256=block.sha256,
        status=models.EvidenceStatus.ACTIVE,
    )
    db.add(link)
    db.commit()
    db.refresh(link)
    return link


@router.post(
    "/claims/{claim_id}/reviews",
    response_model=schemas.ReviewOut,
    status_code=201,
)
def submit_review(
    claim_id: int,
    body: schemas.ReviewCreate,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
) -> models.ReviewDecision:
    if not idempotency_key or not idempotency_key.strip():
        raise ApiError(
            400,
            "MISSING_IDEMPOTENCY_KEY",
            "审核请求必须携带非空的 Idempotency-Key 请求头",
        )
    key = idempotency_key.strip()

    locked_claim = (
        db.query(models.Claim)
        .filter(models.Claim.id == claim_id)
        .with_for_update()
        .one_or_none()
    )
    if locked_claim is None:
        raise ApiError(404, "CLAIM_NOT_FOUND", f"主张 {claim_id} 不存在")

    existing = (
        db.query(models.ReviewDecision)
        .filter(models.ReviewDecision.idempotency_key == key)
        .one_or_none()
    )
    if existing is not None:
        if existing.claim_id != claim_id:
            raise ApiError(
                409,
                "IDEMPOTENCY_KEY_CONFLICT",
                "该幂等键已用于其他主张的审核",
                {"idempotencyKey": key, "claimId": existing.claim_id},
            )
        response.status_code = 200
        return existing

    current_seq = (
        db.scalar(
            select(func.coalesce(func.max(models.ReviewDecision.seq), 0)).where(
                models.ReviewDecision.claim_id == claim_id
            )
        )
        or 0
    )
    if current_seq != body.expected_review_seq:
        raise ApiError(
            409,
            "REVIEW_SEQ_CONFLICT",
            "主张的审核序号已变化，请基于最新审核结论重试",
            {
                "claimId": claim_id,
                "currentReviewSeq": current_seq,
                "expectedReviewSeq": body.expected_review_seq,
            },
        )

    review = models.ReviewDecision(
        claim_id=claim_id,
        seq=current_seq + 1,
        verdict=body.verdict,
        reviewer=body.reviewer,
        rationale=body.rationale,
        idempotency_key=key,
    )
    db.add(review)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ApiError(
            409,
            "IDEMPOTENCY_KEY_CONFLICT",
            "该幂等键已被使用",
            {"idempotencyKey": key},
        )
    db.refresh(review)
    return review
