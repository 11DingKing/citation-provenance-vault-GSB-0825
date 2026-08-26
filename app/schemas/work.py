import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class WorkCreate(BaseModel):
    display_title: str = Field(min_length=1, max_length=512)
    author_display: str | None = Field(default=None, max_length=512)
    note: str | None = None


class WorkRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    normalized_title: str
    display_title: str
    author_display: str | None
    note: str | None
    created_at: datetime
