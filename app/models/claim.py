"""Claim: a submitter-provided assertion awaiting verification."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Claim(Base):
    """A pending claim about a work.

    `original_text` preserves the submitter's exact wording verbatim. The
    service layer never rewrites, summarizes, or enriches it with any external
    or AI-generated content -- storing the human's sentence as-given is the
    whole point of this vault.
    """

    __tablename__ = "claims"

    id: Mapped[int] = mapped_column(primary_key=True)
    work_id: Mapped[int] = mapped_column(
        ForeignKey("works.id", ondelete="CASCADE"), nullable=False, index=True
    )
    original_text: Mapped[str] = mapped_column(Text, nullable=False)
    submitted_by: Mapped[str] = mapped_column(String(256), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    work: Mapped["Work"] = relationship(back_populates="claims")  # noqa: F821
    evidence_links: Mapped[list["EvidenceLink"]] = relationship(  # noqa: F821
        back_populates="claim", cascade="all, delete-orphan"
    )
    review_decisions: Mapped[list["ReviewDecision"]] = relationship(  # noqa: F821
        back_populates="claim", cascade="all, delete-orphan"
    )
