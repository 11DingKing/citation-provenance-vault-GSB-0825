import uuid
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.errors import ConflictError, NotFoundError, ValidationError
from app.models import Edition, EvidenceLink, SourceBlock
from app.models.enums import EvidenceStatus
from app.schemas import SourceBlockCreate, SourceBlockUpdate
from app.services.hashing import sha256_text


def create_source_block(db: Session, data: SourceBlockCreate) -> SourceBlock:
    if db.get(Edition, data.edition_id) is None:
        raise NotFoundError("Edition", data.edition_id)
    existing = db.scalar(
        select(SourceBlock).where(
            SourceBlock.edition_id == data.edition_id,
            SourceBlock.page_number == data.page_number,
            SourceBlock.block_seq == data.block_seq,
        )
    )
    if existing is not None:
        raise ConflictError(
            "SOURCE_BLOCK_ALREADY_EXISTS",
            f"Source block already exists for edition={data.edition_id}, page={data.page_number}, block={data.block_seq}",
        )
    block = SourceBlock(
        id=uuid.uuid4(),
        edition_id=data.edition_id,
        page_number=data.page_number,
        block_seq=data.block_seq,
        text=data.text,
        sha256=sha256_text(data.text),
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.add(block)
    db.flush()
    return block


def get_source_block(db: Session, block_id: uuid.UUID) -> SourceBlock | None:
    return db.get(SourceBlock, block_id)


def find_source_block(
    db: Session, edition_id: uuid.UUID, page_number: int, block_seq: int
) -> SourceBlock | None:
    return db.scalar(
        select(SourceBlock).where(
            SourceBlock.edition_id == edition_id,
            SourceBlock.page_number == page_number,
            SourceBlock.block_seq == block_seq,
        )
    )


def update_source_block(
    db: Session, block_id: uuid.UUID, data: SourceBlockUpdate
) -> tuple[SourceBlock, int]:
    block = db.get(SourceBlock, block_id)
    if block is None:
        raise NotFoundError("SourceBlock", block_id)

    new_hash = sha256_text(data.text)
    if new_hash == block.sha256:
        block.text = data.text
        block.updated_at = datetime.now(timezone.utc)
        db.flush()
        return block, 0

    old_hash = block.sha256
    block.text = data.text
    block.sha256 = new_hash
    block.updated_at = datetime.now(timezone.utc)

    result = db.execute(
        update(EvidenceLink)
        .where(
            EvidenceLink.edition_id == block.edition_id,
            EvidenceLink.page_number == block.page_number,
            EvidenceLink.block_seq == block.block_seq,
            EvidenceLink.source_sha256_at_submission == old_hash,
            EvidenceLink.status == EvidenceStatus.ACTIVE,
        )
        .values(status=EvidenceStatus.STALE)
    )
    stale_count = result.rowcount or 0
    db.flush()
    return block, stale_count


def validate_char_range(block: SourceBlock, char_start: int, char_end: int) -> None:
    text_len = len(block.text)
    if char_start < 0 or char_end > text_len:
        raise ValidationError(
            "CHAR_RANGE_OUT_OF_BOUNDS",
            f"Character range [{char_start}, {char_end}) is outside source text length {text_len}",
            {"charStart": char_start, "charEnd": char_end, "textLength": text_len},
        )
    if char_end <= char_start:
        raise ValidationError(
            "INVALID_CHAR_RANGE",
            "char_end must be greater than char_start",
            {"charStart": char_start, "charEnd": char_end},
        )
