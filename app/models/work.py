import uuid
from datetime import datetime, timezone

from sqlalchemy import String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Work(Base):
    __tablename__ = "works"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    normalized_title: Mapped[str] = mapped_column(String(512), nullable=False, index=True)
    display_title: Mapped[str] = mapped_column(String(512), nullable=False)
    author_display: Mapped[str | None] = mapped_column(String(512), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(default=_utcnow, server_default=func.now(), nullable=False)

    editions: Mapped[list["Edition"]] = relationship(back_populates="work", cascade="all, delete-orphan")
    claims: Mapped[list["Claim"]] = relationship(back_populates="work", cascade="all, delete-orphan")
