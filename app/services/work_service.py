import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Work
from app.schemas import WorkCreate
from app.services.hashing import normalize_title


def create_work(db: Session, data: WorkCreate) -> Work:
    work = Work(
        id=uuid.uuid4(),
        normalized_title=normalize_title(data.display_title),
        display_title=data.display_title,
        author_display=data.author_display,
        note=data.note,
        created_at=datetime.now(timezone.utc),
    )
    db.add(work)
    db.flush()
    return work


def get_work(db: Session, work_id: uuid.UUID) -> Work | None:
    return db.get(Work, work_id)


def list_works(db: Session, limit: int, offset: int) -> tuple[list[Work], int]:
    total = db.scalar(select(func.count()).select_from(Work)) or 0
    stmt = select(Work).order_by(Work.normalized_title.asc(), Work.id.asc()).limit(limit).offset(offset)
    rows = list(db.scalars(stmt).all())
    return rows, total
