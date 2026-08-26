"""Edition endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api import serializers
from app.database import get_db
from app.schemas.edition import EditionCreate, EditionOut
from app.services import edition_service

router = APIRouter(prefix="/editions", tags=["editions"])


@router.post("", response_model=EditionOut, status_code=status.HTTP_201_CREATED)
def create_edition(payload: EditionCreate, db: Session = Depends(get_db)) -> EditionOut:
    return serializers.edition_out(edition_service.create_edition(db, payload))


@router.get("/{edition_id}", response_model=EditionOut)
def get_edition(edition_id: int, db: Session = Depends(get_db)) -> EditionOut:
    return serializers.edition_out(edition_service.get_edition(db, edition_id))
