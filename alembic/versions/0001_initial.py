"""initial schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-08-25 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "works",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("normalized_title", sa.String(length=512), nullable=False),
        sa.Column("display_title", sa.String(length=512), nullable=False),
        sa.Column("author_display", sa.String(length=512), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_works_normalized_title", "works", ["normalized_title"])

    op.create_table(
        "editions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("work_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("edition_year", sa.Integer(), nullable=True),
        sa.Column("edition_label", sa.String(length=512), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["work_id"], ["works.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_editions_work_id", "editions", ["work_id"])

    op.create_table(
        "source_blocks",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("edition_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.Column("block_seq", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["edition_id"], ["editions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "edition_id", "page_number", "block_seq", name="uq_source_block_location"
        ),
    )
    op.create_index("ix_source_blocks_edition_id", "source_blocks", ["edition_id"])
    op.create_index("ix_source_blocks_sha256", "source_blocks", ["sha256"])

    op.create_table(
        "claims",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("work_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("submitter_statement", sa.Text(), nullable=False),
        sa.Column("claimant", sa.String(length=512), nullable=True),
        sa.Column(
            "current_review_seq",
            sa.Integer(),
            server_default="0",
            nullable=False,
        ),
        sa.Column("current_conclusion", sa.String(length=32), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["work_id"], ["works.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_claims_work_id", "claims", ["work_id"])

    op.create_table(
        "evidence_links",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("claim_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("edition_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=False),
        sa.Column("block_seq", sa.Integer(), nullable=False),
        sa.Column("char_start", sa.Integer(), nullable=False),
        sa.Column("char_end", sa.Integer(), nullable=False),
        sa.Column("source_sha256_at_submission", sa.String(length=64), nullable=False),
        sa.Column(
            "status",
            sa.String(length=16),
            server_default="ACTIVE",
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("char_end > char_start", name="ck_evidence_char_range"),
        sa.CheckConstraint("char_start >= 0", name="ck_evidence_char_start_nonneg"),
        sa.ForeignKeyConstraint(["claim_id"], ["claims.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["edition_id"], ["editions.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_evidence_links_claim_id", "evidence_links", ["claim_id"])
    op.create_index("ix_evidence_links_edition_id", "evidence_links", ["edition_id"])

    op.create_table(
        "review_decisions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("claim_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("review_seq", sa.Integer(), nullable=False),
        sa.Column("reviewer_id", sa.String(length=512), nullable=False),
        sa.Column("conclusion", sa.String(length=32), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.String(length=512), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["claim_id"], ["claims.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("claim_id", "review_seq", name="uq_review_claim_seq"),
        sa.UniqueConstraint("idempotency_key", name="uq_review_idempotency_key"),
    )
    op.create_index("ix_review_decisions_claim_id", "review_decisions", ["claim_id"])
    op.create_index(
        "ix_review_decisions_idempotency_key",
        "review_decisions",
        ["idempotency_key"],
    )


def downgrade() -> None:
    op.drop_index("ix_review_decisions_idempotency_key", table_name="review_decisions")
    op.drop_index("ix_review_decisions_claim_id", table_name="review_decisions")
    op.drop_table("review_decisions")

    op.drop_index("ix_evidence_links_edition_id", table_name="evidence_links")
    op.drop_index("ix_evidence_links_claim_id", table_name="evidence_links")
    op.drop_table("evidence_links")

    op.drop_index("ix_claims_work_id", table_name="claims")
    op.drop_table("claims")

    op.drop_index("ix_source_blocks_sha256", table_name="source_blocks")
    op.drop_index("ix_source_blocks_edition_id", table_name="source_blocks")
    op.drop_table("source_blocks")

    op.drop_index("ix_editions_work_id", table_name="editions")
    op.drop_table("editions")

    op.drop_index("ix_works_normalized_title", table_name="works")
    op.drop_table("works")
