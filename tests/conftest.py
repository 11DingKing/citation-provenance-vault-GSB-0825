import os
from pathlib import Path

os.environ["DATABASE_URL"] = "postgresql+psycopg://cpv:cpv@localhost:5441/cpv_test"

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

ADMIN_URL = "postgresql+psycopg://cpv:cpv@localhost:5441/cpv"
TEST_DB = "cpv_test"
ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    admin = create_engine(ADMIN_URL, isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)"))
        conn.execute(text(f"CREATE DATABASE {TEST_DB}"))
    admin.dispose()
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", os.environ["DATABASE_URL"])
    command.upgrade(cfg, "head")
    yield


@pytest.fixture(autouse=True)
def clean_tables():
    yield
    from app.db import engine
    with engine.begin() as conn:
        conn.execute(text(
            "TRUNCATE review_decisions, evidence_links, claims, "
            "source_blocks, editions, works RESTART IDENTITY CASCADE"
        ))


@pytest.fixture
def client():
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)


@pytest.fixture
def basic(client):
    """创建一个作品、一个版本、一个文本块，返回 (work_id, edition_id, block)。"""
    work = client.post("/works", json={"title": "示例作品"}).json()
    edition = client.post("/editions", json={
        "workId": work["id"], "editionYear": 1990, "label": "合成版本",
    }).json()
    block = client.post(f"/editions/{edition['id']}/blocks", json={
        "pageNo": 1, "blockIndex": 0, "text": "这是一段合成文本块内容。",
    }).json()
    return work["id"], edition["id"], block
