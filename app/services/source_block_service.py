"""SourceBlock service: create, fetch, and re-transcribe blocks.

Re-transcribing a block recomputes its content hash. When the hash changes,
evidence links that pinned the old hash are marked STALE so their support is
excluded -- old evidence is never silently repointed at new text.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import ConflictError, NotFoundError
from app.models import EvidenceLink, SourceBlock
from app.models.enums import EvidenceStatus
from app.schemas.source_block import SourceBlockCreate, SourceBlockUpdate
from app.services.edition_service import get_edition
from app.services.hashing import sha256_text


def create_source_block(db: Session, payload: SourceBlockCreate) -> SourceBlock:
    get_edition(db, payload.edition_id)
    existing = db.scalar(
        select(SourceBlock).where(
            SourceBlock.edition_id == payload.edition_id,
            SourceBlock.page_label == payload.page_label,
            SourceBlock.block_index == payload.block_index,
        )
    )
    if existing is not None:
        raise ConflictError(
            "A source block already exists at this (edition, page, block index).",
            details={
                "editionId": payload.edition_id,
                "pageLabel": payload.page_label,
                "blockIndex": payload.block_index,
            },
        )
    block = SourceBlock(
        edition_id=payload.edition_id,
        page_label=payload.page_label,
        block_index=payload.block_index,
        text=payload.text,
        content_sha256=sha256_text(payload.text),
    )
    db.add(block)
    db.commit()
    db.refresh(block)
    return block


def get_source_block(db: Session, block_id: int) -> SourceBlock:
    block = db.get(SourceBlock, block_id)
    if block is None:
        raise NotFoundError(
            f"SourceBlock {block_id} not found.", details={"sourceBlockId": block_id}
        )
    return block


def retranscribe_source_block(
    db: Session, block_id: int, payload: SourceBlockUpdate
) -> SourceBlock:
    """Replace a block's text; mark divergent evidence links STALE.

    If the new text hashes to the same value (no real change), evidence links
    are left untouched.
    """
    block = get_source_block(db, block_id)
    old_hash = block.content_sha256
    new_hash = sha256_text(payload.text)
    block.text = payload.text
    block.content_sha256 = new_hash

    if new_hash != old_hash:
        # The block's canonical hash changed. Any active link whose pinned
        # source_sha256 no longer matches the new hash is now STALE and must
        # be excluded from support counting.
        links = db.scalars(
            select(EvidenceLink).where(
                EvidenceLink.source_block_id == block.id,
                EvidenceLink.status == EvidenceStatus.ACTIVE,
                EvidenceLink.source_sha256 != new_hash,
            )
        )
        for link in links:
            link.status = EvidenceStatus.STALE

    db.commit()
    db.refresh(block)
    return block
