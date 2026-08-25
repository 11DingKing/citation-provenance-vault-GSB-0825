import os
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine.url import make_url

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://vault:vault@localhost:5432/vault_test",
)
os.environ["DATABASE_URL"] = TEST_DATABASE_URL

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _ensure_test_database() -> None:
    url = make_url(TEST_DATABASE_URL)
    admin_engine = create_engine(
        url.set(database="postgres"), isolation_level="AUTOCOMMIT"
    )
    try:
        with admin_engine.connect() as conn:
            exists = conn.scalar(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": url.database},
            )
            if not exists:
                conn.execute(text(f'CREATE DATABASE "{url.database}"'))
    finally:
        admin_engine.dispose()


def _run_migrations() -> None:
    from alembic import command
    from alembic.config import Config

    cfg = Config()
    cfg.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    cfg.set_main_option("sqlalchemy.url", TEST_DATABASE_URL)
    command.upgrade(cfg, "head")


_ensure_test_database()
_run_migrations()

from fastapi.testclient import TestClient  # noqa: E402

from app.db import engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture()
def client():
    with engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE review_decisions, evidence_links, claims, "
                "source_blocks, editions, works RESTART IDENTITY CASCADE"
            )
        )
    with TestClient(app) as test_client:
        yield test_client


class Helpers:
    @staticmethod
    def create_work(client, title="测试作品"):
        r = client.post("/works", json={"title": title})
        assert r.status_code == 201, r.text
        return r.json()

    @staticmethod
    def create_edition(client, work_id, label="测试版本", year=None):
        r = client.post(
            f"/works/{work_id}/editions",
            json={"edition_label": label, "edition_year": year},
        )
        assert r.status_code == 201, r.text
        return r.json()

    @staticmethod
    def create_block(client, edition_id, page_label="P-1", block_seq=1, text=None):
        r = client.post(
            f"/editions/{edition_id}/blocks",
            json={
                "page_label": page_label,
                "block_seq": block_seq,
                "text": text if text is not None else "甲乙丙丁戊己庚辛壬癸",
            },
        )
        assert r.status_code == 201, r.text
        return r.json()

    @staticmethod
    def create_claim(client, work_id, quote="测试主张原句", submitter="tester"):
        r = client.post(
            "/claims",
            json={"work_id": work_id, "submitter": submitter, "quote_text": quote},
        )
        assert r.status_code == 201, r.text
        return r.json()

    @staticmethod
    def add_evidence(
        client,
        claim_id,
        edition_id,
        start=0,
        end=5,
        page_label="P-1",
        block_seq=1,
    ):
        r = client.post(
            f"/claims/{claim_id}/evidence",
            json={
                "edition_id": edition_id,
                "page_label": page_label,
                "block_seq": block_seq,
                "char_start": start,
                "char_end": end,
            },
        )
        assert r.status_code == 201, r.text
        return r.json()

    @staticmethod
    def review(
        client,
        claim_id,
        verdict,
        expected_seq,
        key,
        reviewer="reviewer",
        rationale=None,
    ):
        payload = {
            "reviewer": reviewer,
            "verdict": verdict,
            "expected_review_seq": expected_seq,
        }
        if rationale is not None:
            payload["rationale"] = rationale
        return client.post(
            f"/claims/{claim_id}/reviews",
            json=payload,
            headers={"Idempotency-Key": key},
        )


@pytest.fixture()
def helpers():
    return Helpers
