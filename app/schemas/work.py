"""Schemas for Work resources."""
from __future__ import annotations

from datetime import datetime

from pydantic import Field

from app.schemas.common import CamelModel


class WorkCreate(CamelModel):
    title: str = Field(min_length=1, max_length=512)
    author: str | None = Field(default=None, max_length=512)


class WorkOut(CamelModel):
    id: int
    title: str
    normalized_title: str
    author: str | None
    created_at: datetime
