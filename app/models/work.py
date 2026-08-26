"""Work: an abstract creative work (e.g. a novel)."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Work(Base):
    """A creative work independent of any particular published edition.

    `normalized_title` is a lowercase/trimmed form used as the primary,
    deterministic sort key for claim retrieval. It is supplied by the
    submitter-facing service layer, never inferred from external data.
    """

    __tablename__ = "works"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    normalized_title: Mapped[str] = mapped_column(String(512), nullable=False, index=True)
    author: Mapped[str | None] = mapped_column(String(512), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    editions: Mapped[list["Edition"]] = relationship(  # noqa: F821
        back_populates="work", cascade="all, delete-orphan"
    )
    claims: Mapped[list["Claim"]] = relationship(  # noqa: F821
        back_populates="work", cascade="all, delete-orphan"
    )
