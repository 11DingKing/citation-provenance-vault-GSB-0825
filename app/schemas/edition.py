"""Schemas for Edition resources."""
from __future__ import annotations

from datetime import datetime

from pydantic import Field

from app.schemas.common import CamelModel


class EditionCreate(CamelModel):
    work_id: int
    label: str = Field(min_length=1, max_length=512)
    publisher: str | None = Field(default=None, max_length=512)
    year: int | None = Field(default=None, ge=0, le=3000)


class EditionOut(CamelModel):
    id: int
    work_id: int
    label: str
    publisher: str | None
    year: int | None
    created_at: datetime
