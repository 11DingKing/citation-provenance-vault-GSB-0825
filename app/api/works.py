import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import pagination_params
from app.database import get_db
from app.errors import NotFoundError
from app.schemas import Page, WorkCreate, WorkRead
from app.services import work_service

router = APIRouter(prefix="/works", tags=["works"])


@router.post("", response_model=WorkRead, status_code=status.HTTP_201_CREATED)
def create_work(data: WorkCreate, db: Session = Depends(get_db)) -> WorkRead:
    work = work_service.create_work(db, data)
    db.commit()
    db.refresh(work)
    return WorkRead.model_validate(work)


@router.get("", response_model=Page[WorkRead])
def list_works(
    pagination: tuple[int, int] = Depends(pagination_params),
    db: Session = Depends(get_db),
) -> Page[WorkRead]:
    limit, offset = pagination
    works, total = work_service.list_works(db, limit, offset)
    return Page[WorkRead](
        items=[WorkRead.model_validate(w) for w in works],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{work_id}", response_model=WorkRead)
def get_work(work_id: uuid.UUID, db: Session = Depends(get_db)) -> WorkRead:
    work = work_service.get_work(db, work_id)
    if work is None:
        raise NotFoundError("Work", work_id)
    return WorkRead.model_validate(work)
