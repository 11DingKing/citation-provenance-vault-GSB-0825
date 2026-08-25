from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import models, schemas
from app.deps import get_db
from app.errors import ApiError
from app.hashing import sha256_hex

router = APIRouter(tags=["editions"])


@router.post(
    "/works/{work_id}/editions",
    response_model=schemas.EditionOut,
    status_code=201,
)
def create_edition(
    work_id: int,
    body: schemas.EditionCreate,
    db: Session = Depends(get_db),
) -> models.Edition:
    work = db.get(models.Work, work_id)
    if work is None:
        raise ApiError(404, "WORK_NOT_FOUND", f"作品 {work_id} 不存在")
    duplicate = (
        db.query(models.Edition)
        .filter(
            models.Edition.work_id == work_id,
            models.Edition.edition_label == body.edition_label,
        )
        .one_or_none()
    )
    if duplicate is not None:
        raise ApiError(
            409,
            "EDITION_LABEL_EXISTS",
            "该作品下已存在同名版本标签",
            {"editionId": duplicate.id},
        )
    edition = models.Edition(
        work_id=work_id,
        edition_label=body.edition_label,
        edition_year=body.edition_year,
    )
    db.add(edition)
    db.commit()
    db.refresh(edition)
    return edition


@router.get(
    "/works/{work_id}/editions",
    response_model=list[schemas.EditionOut],
)
def list_editions(
    work_id: int, db: Session = Depends(get_db)
) -> list[models.Edition]:
    work = db.get(models.Work, work_id)
    if work is None:
        raise ApiError(404, "WORK_NOT_FOUND", f"作品 {work_id} 不存在")
    return (
        db.query(models.Edition)
        .filter(models.Edition.work_id == work_id)
        .order_by(
            models.Edition.edition_year.asc().nulls_last(),
            models.Edition.id.asc(),
        )
        .all()
    )


@router.post(
    "/editions/{edition_id}/blocks",
    response_model=schemas.BlockOut,
    status_code=201,
)
def create_block(
    edition_id: int,
    body: schemas.BlockCreate,
    db: Session = Depends(get_db),
) -> models.SourceBlock:
    edition = db.get(models.Edition, edition_id)
    if edition is None:
        raise ApiError(404, "EDITION_NOT_FOUND", f"版本 {edition_id} 不存在")
    duplicate = (
        db.query(models.SourceBlock)
        .filter(
            models.SourceBlock.edition_id == edition_id,
            models.SourceBlock.page_label == body.page_label,
            models.SourceBlock.block_seq == body.block_seq,
        )
        .one_or_none()
    )
    if duplicate is not None:
        raise ApiError(
            409,
            "BLOCK_IDENTITY_EXISTS",
            "该版本下已存在相同页码与块序号的文本块",
            {"blockId": duplicate.id},
        )
    block = models.SourceBlock(
        edition_id=edition_id,
        page_label=body.page_label,
        block_seq=body.block_seq,
        text=body.text,
        sha256=sha256_hex(body.text),
    )
    db.add(block)
    db.commit()
    db.refresh(block)
    return block


@router.get(
    "/editions/{edition_id}/blocks",
    response_model=list[schemas.BlockOut],
)
def list_blocks(
    edition_id: int, db: Session = Depends(get_db)
) -> list[models.SourceBlock]:
    edition = db.get(models.Edition, edition_id)
    if edition is None:
        raise ApiError(404, "EDITION_NOT_FOUND", f"版本 {edition_id} 不存在")
    return (
        db.query(models.SourceBlock)
        .filter(models.SourceBlock.edition_id == edition_id)
        .order_by(
            models.SourceBlock.page_label.asc(),
            models.SourceBlock.block_seq.asc(),
        )
        .all()
    )


@router.patch("/blocks/{block_id}", response_model=schemas.BlockUpdateOut)
def update_block(
    block_id: int,
    body: schemas.BlockUpdate,
    db: Session = Depends(get_db),
) -> schemas.BlockUpdateOut:
    block = db.get(models.SourceBlock, block_id)
    if block is None:
        raise ApiError(404, "SOURCE_BLOCK_NOT_FOUND", f"文本块 {block_id} 不存在")
    new_sha = sha256_hex(body.text)
    block.text = body.text
    block.sha256 = new_sha
    db.flush()
    stale_links_marked = (
        db.query(models.EvidenceLink)
        .filter(
            models.EvidenceLink.source_block_id == block.id,
            models.EvidenceLink.status == models.EvidenceStatus.ACTIVE,
            models.EvidenceLink.source_sha256 != new_sha,
        )
        .update(
            {models.EvidenceLink.status: models.EvidenceStatus.STALE},
            synchronize_session=False,
        )
    )
    db.commit()
    db.refresh(block)
    return schemas.BlockUpdateOut(
        block=schemas.BlockOut.model_validate(block),
        stale_links_marked=stale_links_marked,
    )
