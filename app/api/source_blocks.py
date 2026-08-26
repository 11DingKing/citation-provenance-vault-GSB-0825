import uuid

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.errors import NotFoundError
from app.schemas import SourceBlockCreate, SourceBlockRead, SourceBlockUpdate
from app.services import source_block_service

router = APIRouter(prefix="/source-blocks", tags=["source-blocks"])


class SourceBlockUpdateResponse(BaseModel):
    source_block: SourceBlockRead
    stale_evidence_count: int


@router.post("", response_model=SourceBlockRead, status_code=status.HTTP_201_CREATED)
def create_source_block(data: SourceBlockCreate, db: Session = Depends(get_db)) -> SourceBlockRead:
    block = source_block_service.create_source_block(db, data)
    db.commit()
    db.refresh(block)
    return SourceBlockRead.model_validate(block)


@router.get("/{block_id}", response_model=SourceBlockRead)
def get_source_block(block_id: uuid.UUID, db: Session = Depends(get_db)) -> SourceBlockRead:
    block = source_block_service.get_source_block(db, block_id)
    if block is None:
        raise NotFoundError("SourceBlock", block_id)
    return SourceBlockRead.model_validate(block)


@router.patch("/{block_id}", response_model=SourceBlockUpdateResponse)
def update_source_block(
    block_id: uuid.UUID,
    data: SourceBlockUpdate,
    db: Session = Depends(get_db),
) -> SourceBlockUpdateResponse:
    block, stale_count = source_block_service.update_source_block(db, block_id, data)
    db.commit()
    db.refresh(block)
    return SourceBlockUpdateResponse(
        source_block=SourceBlockRead.model_validate(block),
        stale_evidence_count=stale_count,
    )
