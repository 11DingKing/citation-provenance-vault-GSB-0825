import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class SourceBlockCreate(BaseModel):
    edition_id: uuid.UUID
    page_number: int = Field(ge=0)
    block_seq: int = Field(ge=0)
    text: str = Field(min_length=1)


class SourceBlockUpdate(BaseModel):
    text: str = Field(min_length=1)


class SourceBlockRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    edition_id: uuid.UUID
    page_number: int
    block_seq: int
    text: str
    sha256: str
    created_at: datetime
    updated_at: datetime
