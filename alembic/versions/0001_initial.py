"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-08-26

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

review_verdict = postgresql.ENUM(
    "SUPPORTED", "CONTRADICTED", "INSUFFICIENT", name="review_verdict", create_type=False
)
evidence_status = postgresql.ENUM("ACTIVE", "STALE", name="evidence_status", create_type=False)


def upgrade() -> None:
    bind = op.get_bind()
    review_verdict.create(bind, checkfirst=True)
    evidence_status.create(bind, checkfirst=True)

    op.create_table(
        "works",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("normalized_title", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_works_normalized_title", "works", ["normalized_title"])

    op.create_table(
        "editions",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("work_id", sa.BigInteger(), nullable=False),
        sa.Column("edition_year", sa.Integer(), nullable=True),
        sa.Column("label", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["work_id"], ["works.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_editions_work_id", "editions", ["work_id"])

    op.create_table(
        "source_blocks",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("edition_id", sa.BigInteger(), nullable=False),
        sa.Column("page_no", sa.Integer(), nullable=False),
        sa.Column("block_index", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("sha256", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["edition_id"], ["editions.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("edition_id", "page_no", "block_index", name="uq_source_block"),
    )
    op.create_index("ix_source_blocks_edition_id", "source_blocks", ["edition_id"])

    op.create_table(
        "claims",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("work_id", sa.BigInteger(), nullable=False),
        sa.Column("submitter", sa.Text(), nullable=False),
        sa.Column("original_sentence", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["work_id"], ["works.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_claims_work_id", "claims", ["work_id"])

    op.create_table(
        "evidence_links",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("claim_id", sa.BigInteger(), nullable=False),
        sa.Column("edition_id", sa.BigInteger(), nullable=False),
        sa.Column("page_no", sa.Integer(), nullable=False),
        sa.Column("block_index", sa.Integer(), nullable=False),
        sa.Column("char_start", sa.Integer(), nullable=False),
        sa.Column("char_end", sa.Integer(), nullable=False),
        sa.Column("source_sha256", sa.Text(), nullable=False),
        sa.Column("excerpt", sa.Text(), nullable=False),
        sa.Column("status", evidence_status, nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["claim_id"], ["claims.id"]),
        sa.ForeignKeyConstraint(["edition_id"], ["editions.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_evidence_claim", "evidence_links", ["claim_id"])
    op.create_index(
        "ix_evidence_block", "evidence_links", ["edition_id", "page_no", "block_index"]
    )

    op.create_table(
        "review_decisions",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("claim_id", sa.BigInteger(), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("verdict", review_verdict, nullable=False),
        sa.Column("reviewer", sa.Text(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["claim_id"], ["claims.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("claim_id", "seq", name="uq_review_claim_seq"),
        sa.UniqueConstraint("idempotency_key", name="uq_review_decisions_idempotency_key"),
    )
    op.create_index("ix_review_decisions_claim_id", "review_decisions", ["claim_id"])

    # ReviewDecision 不可变：数据库层禁止 UPDATE / DELETE。
    op.execute(
        """
        CREATE OR REPLACE FUNCTION reject_review_decision_mutation()
        RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'review_decisions is immutable: UPDATE/DELETE are forbidden';
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER review_decisions_immutable
        BEFORE UPDATE OR DELETE ON review_decisions
        FOR EACH ROW EXECUTE FUNCTION reject_review_decision_mutation();
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS review_decisions_immutable ON review_decisions")
    op.execute("DROP FUNCTION IF EXISTS reject_review_decision_mutation")
    op.drop_table("review_decisions")
    op.drop_table("evidence_links")
    op.drop_table("claims")
    op.drop_table("source_blocks")
    op.drop_table("editions")
    op.drop_table("works")
    bind = op.get_bind()
    evidence_status.drop(bind, checkfirst=True)
    review_verdict.drop(bind, checkfirst=True)
