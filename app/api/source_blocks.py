"""SourceBlock endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api import serializers
from app.database import get_db
from app.schemas.source_block import SourceBlockCreate, SourceBlockOut, SourceBlockUpdate
from app.services import source_block_service

router = APIRouter(prefix="/source-blocks", tags=["source-blocks"])


@router.post("", response_model=SourceBlockOut, status_code=status.HTTP_201_CREATED)
def create_source_block(
    payload: SourceBlockCreate, db: Session = Depends(get_db)
) -> SourceBlockOut:
    return serializers.source_block_out(
        source_block_service.create_source_block(db, payload)
    )


@router.get("/{block_id}", response_model=SourceBlockOut)
def get_source_block(block_id: int, db: Session = Depends(get_db)) -> SourceBlockOut:
    return serializers.source_block_out(
        source_block_service.get_source_block(db, block_id)
    )


@router.put("/{block_id}", response_model=SourceBlockOut)
def retranscribe_source_block(
    block_id: int, payload: SourceBlockUpdate, db: Session = Depends(get_db)
) -> SourceBlockOut:
    """Re-transcribe a block's text; divergent evidence links become STALE."""
    return serializers.source_block_out(
        source_block_service.retranscribe_source_block(db, block_id, payload)
    )
