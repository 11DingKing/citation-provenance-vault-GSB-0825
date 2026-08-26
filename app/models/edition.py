"""Edition: a specific published/entered version of a Work."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Edition(Base):
    """A concrete edition of a work.

    `year` is nullable on purpose: many submitted editions have unknown
    publication years, and retrieval must order those last (NULLS LAST).
    """

    __tablename__ = "editions"

    id: Mapped[int] = mapped_column(primary_key=True)
    work_id: Mapped[int] = mapped_column(
        ForeignKey("works.id", ondelete="CASCADE"), nullable=False, index=True
    )
    label: Mapped[str] = mapped_column(String(512), nullable=False)
    publisher: Mapped[str | None] = mapped_column(String(512), nullable=True)
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    work: Mapped["Work"] = relationship(back_populates="editions")  # noqa: F821
    source_blocks: Mapped[list["SourceBlock"]] = relationship(  # noqa: F821
        back_populates="edition", cascade="all, delete-orphan"
    )
    evidence_links: Mapped[list["EvidenceLink"]] = relationship(  # noqa: F821
        back_populates="edition"
    )
