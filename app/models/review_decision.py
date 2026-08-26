"""ReviewDecision: an immutable, append-only reviewer verdict on a claim."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.enums import ReviewVerdict


class ReviewDecision(Base):
    """One reviewer verdict in a claim's append-only decision log.

    Decisions are never mutated or deleted; the claim's *current* status is
    whichever decision has the highest `seq` for that claim. Concurrency is
    controlled two ways:

    * `(claim_id, seq)` is unique, so two reviewers targeting the same next
      sequence collide -- one commits, the other gets a 409.
    * `(claim_id, idempotency_key)` is unique, so a retried request with the
      same Idempotency-Key returns the already-recorded decision instead of
      writing a duplicate.
    """

    __tablename__ = "review_decisions"
    __table_args__ = (
        UniqueConstraint("claim_id", "seq", name="uq_review_claim_seq"),
        UniqueConstraint(
            "claim_id", "idempotency_key", name="uq_review_claim_idempotency"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    claim_id: Mapped[int] = mapped_column(
        ForeignKey("claims.id", ondelete="CASCADE"), nullable=False, index=True
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    verdict: Mapped[ReviewVerdict] = mapped_column(
        Enum(ReviewVerdict, name="review_verdict"), nullable=False
    )
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    reviewer: Mapped[str] = mapped_column(String(256), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(256), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    claim: Mapped["Claim"] = relationship(back_populates="review_decisions")  # noqa: F821
