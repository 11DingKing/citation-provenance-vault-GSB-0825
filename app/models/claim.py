import uuid
from datetime import datetime, timezone

from sqlalchemy import ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.enums import Conclusion


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Claim(Base):
    __tablename__ = "claims"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    work_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("works.id", ondelete="CASCADE"), nullable=False, index=True
    )
    submitter_statement: Mapped[str] = mapped_column(Text, nullable=False)
    claimant: Mapped[str | None] = mapped_column(String(512), nullable=True)
    current_review_seq: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    current_conclusion: Mapped[Conclusion | None] = mapped_column(
        String(32), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(default=_utcnow, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        default=_utcnow, server_default=func.now(), onupdate=_utcnow, nullable=False
    )

    work: Mapped["Work"] = relationship(back_populates="claims")
    evidence_links: Mapped[list["EvidenceLink"]] = relationship(
        back_populates="claim", cascade="all, delete-orphan"
    )
    reviews: Mapped[list["ReviewDecision"]] = relationship(
        back_populates="claim", cascade="all, delete-orphan", order_by="ReviewDecision.review_seq"
    )
