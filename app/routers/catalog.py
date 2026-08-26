from fastapi import APIRouter, Depends
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..db import get_db
from ..errors import ApiError, not_found
from ..hashing import normalize_title, sha256_text
from ..models import Edition, EvidenceLink, EvidenceStatus, SourceBlock, Work
from ..schemas import (
    BlockCreate,
    BlockOut,
    BlockUpdate,
    BlockUpdateOut,
    EditionCreate,
    EditionOut,
    WorkCreate,
    WorkOut,
)

router = APIRouter(tags=["catalog"])


@router.post("/works", response_model=WorkOut, status_code=201)
def create_work(payload: WorkCreate, db: Session = Depends(get_db)):
    work = Work(
        title=payload.title,
        normalized_title=payload.normalizedTitle or normalize_title(payload.title),
    )
    db.add(work)
    db.commit()
    db.refresh(work)
    return work


@router.get("/works/{work_id}", response_model=WorkOut)
def get_work(work_id: int, db: Session = Depends(get_db)):
    work = db.get(Work, work_id)
    if work is None:
        raise not_found("work", work_id)
    return work


@router.post("/editions", response_model=EditionOut, status_code=201)
def create_edition(payload: EditionCreate, db: Session = Depends(get_db)):
    if db.get(Work, payload.workId) is None:
        raise not_found("work", payload.workId)
    edition = Edition(
        work_id=payload.workId,
        edition_year=payload.editionYear,
        label=payload.label,
    )
    db.add(edition)
    db.commit()
    db.refresh(edition)
    return edition


@router.get("/editions/{edition_id}", response_model=EditionOut)
def get_edition(edition_id: int, db: Session = Depends(get_db)):
    edition = db.get(Edition, edition_id)
    if edition is None:
        raise not_found("edition", edition_id)
    return edition


@router.post("/editions/{edition_id}/blocks", response_model=BlockOut, status_code=201)
def create_block(edition_id: int, payload: BlockCreate, db: Session = Depends(get_db)):
    if db.get(Edition, edition_id) is None:
        raise not_found("edition", edition_id)
    existing = db.scalar(
        select(SourceBlock).where(
            SourceBlock.edition_id == edition_id,
            SourceBlock.page_no == payload.pageNo,
            SourceBlock.block_index == payload.blockIndex,
        )
    )
    if existing is not None:
        raise ApiError(409, "CONFLICT", "source block already exists",
                       {"pageNo": payload.pageNo, "blockIndex": payload.blockIndex})
    block = SourceBlock(
        edition_id=edition_id,
        page_no=payload.pageNo,
        block_index=payload.blockIndex,
        text=payload.text,
        sha256=sha256_text(payload.text),
    )
    db.add(block)
    db.commit()
    db.refresh(block)
    return block


@router.get("/editions/{edition_id}/blocks", response_model=list[BlockOut])
def list_blocks(edition_id: int, db: Session = Depends(get_db)):
    if db.get(Edition, edition_id) is None:
        raise not_found("edition", edition_id)
    return list(db.scalars(
        select(SourceBlock)
        .where(SourceBlock.edition_id == edition_id)
        .order_by(SourceBlock.page_no, SourceBlock.block_index)
    ))


@router.patch("/editions/{edition_id}/blocks", response_model=BlockUpdateOut)
def update_block(edition_id: int, payload: BlockUpdate, db: Session = Depends(get_db)):
    block = db.scalar(
        select(SourceBlock)
        .where(
            SourceBlock.edition_id == edition_id,
            SourceBlock.page_no == payload.pageNo,
            SourceBlock.block_index == payload.blockIndex,
        )
        .with_for_update()
    )
    if block is None:
        raise not_found("source_block", f"{edition_id}/{payload.pageNo}/{payload.blockIndex}")
    block.text = payload.text
    block.sha256 = sha256_text(payload.text)
    # 源块哈希变化：旧证据不静默更新，标记 STALE 并保留其提交时哈希。
    result = db.execute(
        update(EvidenceLink)
        .where(
            EvidenceLink.edition_id == edition_id,
            EvidenceLink.page_no == payload.pageNo,
            EvidenceLink.block_index == payload.blockIndex,
            EvidenceLink.status == EvidenceStatus.ACTIVE,
            EvidenceLink.source_sha256 != block.sha256,
        )
        .values(status=EvidenceStatus.STALE)
    )
    db.commit()
    db.refresh(block)
    return BlockUpdateOut(block=BlockOut.model_validate(block), staleMarked=result.rowcount)
