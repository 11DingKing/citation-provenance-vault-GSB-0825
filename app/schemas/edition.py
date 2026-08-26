import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class EditionCreate(BaseModel):
    work_id: uuid.UUID
    edition_year: int | None = Field(default=None, ge=0, le=9999)
    edition_label: str | None = Field(default=None, max_length=512)
    note: str | None = None


class EditionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    work_id: uuid.UUID
    edition_year: int | None
    edition_label: str | None
    note: str | None
    created_at: datetime
