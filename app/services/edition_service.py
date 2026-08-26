"""Edition service: create and fetch editions."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.errors import NotFoundError
from app.models import Edition
from app.schemas.edition import EditionCreate
from app.services.work_service import get_work


def create_edition(db: Session, payload: EditionCreate) -> Edition:
    # Ensures the parent work exists (raises NotFoundError otherwise).
    get_work(db, payload.work_id)
    edition = Edition(
        work_id=payload.work_id,
        label=payload.label,
        publisher=payload.publisher,
        year=payload.year,
    )
    db.add(edition)
    db.commit()
    db.refresh(edition)
    return edition


def get_edition(db: Session, edition_id: int) -> Edition:
    edition = db.get(Edition, edition_id)
    if edition is None:
        raise NotFoundError(
            f"Edition {edition_id} not found.", details={"editionId": edition_id}
        )
    return edition
