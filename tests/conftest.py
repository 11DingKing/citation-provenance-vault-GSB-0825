import os
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+psycopg2://citation:citation@localhost:5435/citation_test",
)

from alembic import command
from alembic.config import Config

from app.database import Base, SessionLocal, engine
from app.main import app

PROJECT_ROOT = Path(__file__).resolve().parent.parent

TABLES = [
    "review_decisions",
    "evidence_links",
    "claims",
    "source_blocks",
    "editions",
    "works",
]


def _ensure_test_database(database_url: str) -> None:
    tmp = database_url.rsplit("/", 1)
    db_name = tmp[1]
    server_url = tmp[0] + "/postgres"
    admin_engine = create_engine(server_url, isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as conn:
        exists = conn.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": db_name}
        )
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{db_name}"'))
    admin_engine.dispose()


@pytest.fixture(scope="session", autouse=True)
def _database():
    from app.config import get_settings

    settings = get_settings()
    _ensure_test_database(settings.database_url)

    cfg = Config(str(PROJECT_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    cfg.set_main_option("sqlalchemy.url", settings.database_url)
    command.upgrade(cfg, "head")
    yield
    command.downgrade(cfg, "base")


@pytest.fixture(autouse=True)
def _clean_tables():
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE TABLE {', '.join(TABLES)} RESTART IDENTITY CASCADE"))
    yield


@pytest.fixture()
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def unique_id() -> str:
    return uuid.uuid4().hex
