"""SourceBlock: a text block extracted from a page image of an edition."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class SourceBlock(Base):
    """A transcribed text block at a (page, block index) location.

    `content_sha256` is the canonical hash of `text` at storage time. When a
    block's text is re-transcribed the hash changes, and any evidence links
    that pinned the previous hash are marked STALE rather than silently
    re-pointed.

    `page_label` is a human-provided page marker (may be a printed page number
    or a scan label). It is intentionally free-form text: for synthetic
    fixtures it must NOT masquerade as a real bibliographic page number.
    """

    __tablename__ = "source_blocks"
    __table_args__ = (
        UniqueConstraint("edition_id", "page_label", "block_index", name="uq_block_location"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    edition_id: Mapped[int] = mapped_column(
        ForeignKey("editions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    page_label: Mapped[str] = mapped_column(String(128), nullable=False)
    block_index: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    edition: Mapped["Edition"] = relationship(back_populates="source_blocks")  # noqa: F821
    evidence_links: Mapped[list["EvidenceLink"]] = relationship(  # noqa: F821
        back_populates="source_block"
    )
