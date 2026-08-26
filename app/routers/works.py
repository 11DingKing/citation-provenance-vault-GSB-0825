from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import models, schemas
from app.deps import get_db
from app.errors import ApiError
from app.normalize import normalize_title

router = APIRouter(prefix="/works", tags=["works"])


@router.post("", response_model=schemas.WorkOut, status_code=201)
def create_work(body: schemas.WorkCreate, db: Session = Depends(get_db)) -> models.Work:
    work = models.Work(
        title=body.title,
        normalized_title=normalize_title(body.title),
    )
    db.add(work)
    db.commit()
    db.refresh(work)
    return work


@router.get("", response_model=list[schemas.WorkOut])
def list_works(db: Session = Depends(get_db)) -> list[models.Work]:
    return (
        db.query(models.Work)
        .order_by(models.Work.normalized_title.asc(), models.Work.id.asc())
        .all()
    )


@router.get("/{work_id}", response_model=schemas.WorkOut)
def get_work(work_id: int, db: Session = Depends(get_db)) -> models.Work:
    work = db.get(models.Work, work_id)
    if work is None:
        raise ApiError(404, "WORK_NOT_FOUND", f"作品 {work_id} 不存在")
    return work
