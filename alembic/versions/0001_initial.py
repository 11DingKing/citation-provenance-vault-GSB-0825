"""initial schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-08-25
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


verdict_type = postgresql.ENUM(
    "SUPPORTED",
    "CONTRADICTED",
    "INSUFFICIENT",
    name="verdict",
    create_type=False,
)
evidence_status_type = postgresql.ENUM(
    "ACTIVE",
    "STALE",
    name="evidence_status",
    create_type=False,
)


def upgrade() -> None:
    postgresql.ENUM(
        "SUPPORTED", "CONTRADICTED", "INSUFFICIENT", name="verdict"
    ).create(op.get_bind(), checkfirst=True)
    postgresql.ENUM("ACTIVE", "STALE", name="evidence_status").create(
        op.get_bind(), checkfirst=True
    )

    op.create_table(
        "works",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("normalized_title", sa.String(length=500), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_works_normalized_title", "works", ["normalized_title"]
    )

    op.create_table(
        "editions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "work_id",
            sa.Integer(),
            sa.ForeignKey("works.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("edition_label", sa.String(length=500), nullable=False),
        sa.Column("edition_year", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "work_id", "edition_label", name="uq_editions_work_label"
        ),
    )

    op.create_table(
        "source_blocks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "edition_id",
            sa.Integer(),
            sa.ForeignKey("editions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("page_label", sa.String(length=64), nullable=False),
        sa.Column("block_seq", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "edition_id",
            "page_label",
            "block_seq",
            name="uq_blocks_identity",
        ),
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
        sa.Column("submitter", sa.String(length=200), nullable=False),
        sa.Column("quote_text", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )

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
            sa.ForeignKey("editions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "source_block_id",
            sa.Integer(),
            sa.ForeignKey("source_blocks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("page_label", sa.String(length=64), nullable=False),
        sa.Column("block_seq", sa.Integer(), nullable=False),
        sa.Column("char_start", sa.Integer(), nullable=False),
        sa.Column("char_end", sa.Integer(), nullable=False),
        sa.Column("source_sha256", sa.String(length=64), nullable=False),
        sa.Column(
            "status",
            evidence_status_type,
            nullable=False,
            server_default="ACTIVE",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_evidence_links_claim_status",
        "evidence_links",
        ["claim_id", "status"],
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
        sa.Column(
            "verdict",
            verdict_type,
            nullable=False,
        ),
        sa.Column("reviewer", sa.String(length=200), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.String(length=200), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("claim_id", "seq", name="uq_reviews_claim_seq"),
        sa.UniqueConstraint(
            "idempotency_key", name="uq_reviews_idempotency_key"
        ),
    )


def downgrade() -> None:
    op.drop_table("review_decisions")
    op.drop_index("ix_evidence_links_claim_status", table_name="evidence_links")
    op.drop_table("evidence_links")
    op.drop_table("claims")
    op.drop_table("source_blocks")
    op.drop_table("editions")
    op.drop_index("ix_works_normalized_title", table_name="works")
    op.drop_table("works")
    postgresql.ENUM(name="evidence_status").drop(
        op.get_bind(), checkfirst=True
    )
    postgresql.ENUM(name="verdict").drop(op.get_bind(), checkfirst=True)
