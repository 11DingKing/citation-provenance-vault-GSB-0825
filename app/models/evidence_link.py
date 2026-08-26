"""EvidenceLink: connects a claim to an exact span within a source block."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.enums import EvidenceStatus


class EvidenceLink(Base):
    """Traceable evidence: a claim cites an exact character range of a block.

    The link records the `edition_id`, page label, block index, an exact
    `[char_start, char_end)` character interval, and the `source_sha256` that
    was observed at submission time. If the underlying source block's hash
    later diverges from `source_sha256`, the link is flagged STALE and drops
    out of support counting -- old evidence is never silently updated.
    """

    __tablename__ = "evidence_links"
    __table_args__ = (
        CheckConstraint("char_start >= 0", name="ck_evidence_char_start_nonneg"),
        CheckConstraint("char_end > char_start", name="ck_evidence_char_range"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    claim_id: Mapped[int] = mapped_column(
        ForeignKey("claims.id", ondelete="CASCADE"), nullable=False, index=True
    )
    edition_id: Mapped[int] = mapped_column(
        ForeignKey("editions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    source_block_id: Mapped[int] = mapped_column(
        ForeignKey("source_blocks.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    page_label: Mapped[str] = mapped_column(String(128), nullable=False)
    block_index: Mapped[int] = mapped_column(Integer, nullable=False)
    char_start: Mapped[int] = mapped_column(Integer, nullable=False)
    char_end: Mapped[int] = mapped_column(Integer, nullable=False)
    source_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[EvidenceStatus] = mapped_column(
        Enum(EvidenceStatus, name="evidence_status"),
        nullable=False,
        default=EvidenceStatus.ACTIVE,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    claim: Mapped["Claim"] = relationship(back_populates="evidence_links")  # noqa: F821
    edition: Mapped["Edition"] = relationship(back_populates="evidence_links")  # noqa: F821
    source_block: Mapped["SourceBlock"] = relationship(  # noqa: F821
        back_populates="evidence_links"
    )
