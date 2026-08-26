"""Schemas for SourceBlock resources."""
from __future__ import annotations

from datetime import datetime

from pydantic import Field

from app.schemas.common import CamelModel


class SourceBlockCreate(CamelModel):
    edition_id: int
    page_label: str = Field(min_length=1, max_length=128)
    block_index: int = Field(ge=0)
    text: str = Field(min_length=1)


class SourceBlockUpdate(CamelModel):
    """Re-transcription of an existing block's text.

    Changing text recomputes the content hash, which in turn marks any
    evidence links pinned to the old hash as STALE.
    """

    text: str = Field(min_length=1)


class SourceBlockOut(CamelModel):
    id: int
    edition_id: int
    page_label: str
    block_index: int
    text: str
    content_sha256: str
    created_at: datetime
    updated_at: datetime
