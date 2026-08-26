"""Work service: create and fetch works."""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import NotFoundError
from app.models import Work
from app.schemas.work import WorkCreate
from app.services.hashing import normalize_title


def create_work(db: Session, payload: WorkCreate) -> Work:
    work = Work(
        title=payload.title,
        normalized_title=normalize_title(payload.title),
        author=payload.author,
    )
    db.add(work)
    db.commit()
    db.refresh(work)
    return work


def get_work(db: Session, work_id: int) -> Work:
    work = db.get(Work, work_id)
    if work is None:
        raise NotFoundError(f"Work {work_id} not found.", details={"workId": work_id})
    return work


def list_works(db: Session, limit: int, offset: int) -> tuple[list[Work], int]:
    total = db.scalar(select(func.count()).select_from(Work)) or 0
    rows = list(
        db.scalars(
            select(Work)
            .order_by(Work.normalized_title.asc(), Work.id.asc())
            .limit(limit)
            .offset(offset)
        )
    )
    return rows, total
