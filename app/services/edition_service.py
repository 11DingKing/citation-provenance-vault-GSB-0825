import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import NotFoundError
from app.models import Edition, Work
from app.schemas import EditionCreate


def create_edition(db: Session, data: EditionCreate) -> Edition:
    if db.get(Work, data.work_id) is None:
        raise NotFoundError("Work", data.work_id)
    edition = Edition(
        id=uuid.uuid4(),
        work_id=data.work_id,
        edition_year=data.edition_year,
        edition_label=data.edition_label,
        note=data.note,
        created_at=datetime.now(timezone.utc),
    )
    db.add(edition)
    db.flush()
    return edition


def get_edition(db: Session, edition_id: uuid.UUID) -> Edition | None:
    return db.get(Edition, edition_id)


def list_editions_for_work(db: Session, work_id: uuid.UUID) -> list[Edition]:
    return list(
        db.scalars(
            select(Edition)
            .where(Edition.work_id == work_id)
            .order_by(Edition.edition_year.asc().nulls_last(), Edition.id.asc())
        ).all()
    )
