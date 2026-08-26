"""initial schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-08-26

Creates the full provenance-vault schema: works, editions, source_blocks,
claims, evidence_links (with STALE/ACTIVE status), and the append-only
review_decisions log with per-claim seq and idempotency uniqueness.
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None

review_verdict = sa.Enum(
    "SUPPORTED", "CONTRADICTED", "INSUFFICIENT", name="review_verdict"
)
evidence_status = sa.Enum("ACTIVE", "STALE", name="evidence_status")


def upgrade() -> None:
    op.create_table(
        "works",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(length=512), nullable=False),
        sa.Column("normalized_title", sa.String(length=512), nullable=False),
        sa.Column("author", sa.String(length=512), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index("ix_works_normalized_title", "works", ["normalized_title"])

    op.create_table(
        "editions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "work_id",
            sa.Integer(),
            sa.ForeignKey("works.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("label", sa.String(length=512), nullable=False),
        sa.Column("publisher", sa.String(length=512), nullable=True),
        sa.Column("year", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index("ix_editions_work_id", "editions", ["work_id"])

    op.create_table(
        "source_blocks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "edition_id",
            sa.Integer(),
            sa.ForeignKey("editions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("page_label", sa.String(length=128), nullable=False),
        sa.Column("block_index", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("content_sha256", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "edition_id", "page_label", "block_index", name="uq_block_location"
        ),
    )
    op.create_index("ix_source_blocks_edition_id", "source_blocks", ["edition_id"])
    op.create_index(
        "ix_source_blocks_content_sha256", "source_blocks", ["content_sha256"]
    )

    op.create_table(
        "claims",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "work_id",
            sa.Integer(),
            sa.ForeignKey("works.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("original_text", sa.Text(), nullable=False),
        sa.Column("submitted_by", sa.String(length=256), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index("ix_claims_work_id", "claims", ["work_id"])

    op.create_table(
        "evidence_links",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "claim_id",
            sa.Integer(),
            sa.ForeignKey("claims.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "edition_id",
            sa.Integer(),
            sa.ForeignKey("editions.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "source_block_id",
            sa.Integer(),
            sa.ForeignKey("source_blocks.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("page_label", sa.String(length=128), nullable=False),
        sa.Column("block_index", sa.Integer(), nullable=False),
        sa.Column("char_start", sa.Integer(), nullable=False),
        sa.Column("char_end", sa.Integer(), nullable=False),
        sa.Column("source_sha256", sa.String(length=64), nullable=False),
        sa.Column("status", evidence_status, nullable=False, server_default="ACTIVE"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("char_start >= 0", name="ck_evidence_char_start_nonneg"),
        sa.CheckConstraint("char_end > char_start", name="ck_evidence_char_range"),
    )
    op.create_index("ix_evidence_links_claim_id", "evidence_links", ["claim_id"])
    op.create_index("ix_evidence_links_edition_id", "evidence_links", ["edition_id"])
    op.create_index(
        "ix_evidence_links_source_block_id", "evidence_links", ["source_block_id"]
    )

    op.create_table(
        "review_decisions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "claim_id",
            sa.Integer(),
            sa.ForeignKey("claims.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("verdict", review_verdict, nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("reviewer", sa.String(length=256), nullable=False),
        sa.Column("idempotency_key", sa.String(length=256), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("claim_id", "seq", name="uq_review_claim_seq"),
        sa.UniqueConstraint(
            "claim_id", "idempotency_key", name="uq_review_claim_idempotency"
        ),
    )
    op.create_index("ix_review_decisions_claim_id", "review_decisions", ["claim_id"])


def downgrade() -> None:
    op.drop_index("ix_review_decisions_claim_id", table_name="review_decisions")
    op.drop_table("review_decisions")
    op.drop_index("ix_evidence_links_source_block_id", table_name="evidence_links")
    op.drop_index("ix_evidence_links_edition_id", table_name="evidence_links")
    op.drop_index("ix_evidence_links_claim_id", table_name="evidence_links")
    op.drop_table("evidence_links")
    op.drop_index("ix_claims_work_id", table_name="claims")
    op.drop_table("claims")
    op.drop_index("ix_source_blocks_content_sha256", table_name="source_blocks")
    op.drop_index("ix_source_blocks_edition_id", table_name="source_blocks")
    op.drop_table("source_blocks")
    op.drop_index("ix_editions_work_id", table_name="editions")
    op.drop_table("editions")
    op.drop_index("ix_works_normalized_title", table_name="works")
    op.drop_table("works")
    evidence_status.drop(op.get_bind(), checkfirst=True)
    review_verdict.drop(op.get_bind(), checkfirst=True)
