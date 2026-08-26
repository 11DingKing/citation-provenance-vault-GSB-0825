"""Work endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api import serializers
from app.api.deps import Pagination, pagination_params
from app.database import get_db
from app.schemas.common import Page, PageMeta
from app.schemas.work import WorkCreate, WorkOut
from app.services import work_service

router = APIRouter(prefix="/works", tags=["works"])


@router.post("", response_model=WorkOut, status_code=status.HTTP_201_CREATED)
def create_work(payload: WorkCreate, db: Session = Depends(get_db)) -> WorkOut:
    work = work_service.create_work(db, payload)
    return serializers.work_out(work)


@router.get("/{work_id}", response_model=WorkOut)
def get_work(work_id: int, db: Session = Depends(get_db)) -> WorkOut:
    return serializers.work_out(work_service.get_work(db, work_id))


@router.get("", response_model=Page[WorkOut])
def list_works(
    page: Pagination = Depends(pagination_params), db: Session = Depends(get_db)
) -> Page[WorkOut]:
    rows, total = work_service.list_works(db, page.limit, page.offset)
    return Page[WorkOut](
        items=[serializers.work_out(w) for w in rows],
        page=PageMeta(total=total, limit=page.limit, offset=page.offset, count=len(rows)),
    )
