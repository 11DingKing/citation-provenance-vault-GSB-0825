import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.errors import NotFoundError
from app.schemas import EditionCreate, EditionRead
from app.services import edition_service

router = APIRouter(prefix="/editions", tags=["editions"])


@router.post("", response_model=EditionRead, status_code=status.HTTP_201_CREATED)
def create_edition(data: EditionCreate, db: Session = Depends(get_db)) -> EditionRead:
    edition = edition_service.create_edition(db, data)
    db.commit()
    db.refresh(edition)
    return EditionRead.model_validate(edition)


@router.get("/{edition_id}", response_model=EditionRead)
def get_edition(edition_id: uuid.UUID, db: Session = Depends(get_db)) -> EditionRead:
    edition = edition_service.get_edition(db, edition_id)
    if edition is None:
        raise NotFoundError("Edition", edition_id)
    return EditionRead.model_validate(edition)
