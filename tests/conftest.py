"""Pytest fixtures.

Tests run against a real PostgreSQL database (matching the production stack and,
critically, its unique-constraint semantics used by the concurrent-review test).
A dedicated database -- the configured one with a ``_test`` suffix -- is created
on the fly so running ``pytest`` never clobbers development data.

Nothing here touches the network beyond the local Postgres in docker-compose.
"""
from __future__ import annotations

from collections.abc import Iterator
from urllib.parse import urlsplit, urlunsplit

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings
from app.database import Base, get_db

# Import models so all tables are registered on Base.metadata.
import app.models  # noqa: F401,E402
from app.main import app as fastapi_app  # noqa: E402


def _test_database_url() -> str:
    url = make_url(get_settings().database_url)
    db_name = (url.database or "cpv") + "_test"
    return url.set(database=db_name).render_as_string(hide_password=False)


def _maintenance_url(test_url: str) -> str:
    # Connect to the default 'postgres' database to create/drop the test DB.
    parts = urlsplit(test_url)
    return urlunsplit((parts.scheme, parts.netloc, "/postgres", parts.query, parts.fragment))


def _ensure_test_database(test_url: str) -> None:
    db_name = make_url(test_url).database
    admin = create_engine(_maintenance_url(test_url), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": db_name}
        ).scalar()
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{db_name}"'))
    admin.dispose()


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    test_url = _test_database_url()
    _ensure_test_database(test_url)
    eng = create_engine(test_url, future=True)
    # Create the schema directly from metadata (equivalent to the migration).
    Base.metadata.create_all(eng)
    yield eng
    Base.metadata.drop_all(eng)
    eng.dispose()


@pytest.fixture(scope="session")
def session_factory(engine: Engine) -> sessionmaker:
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)


@pytest.fixture(autouse=True)
def _clean_tables(engine: Engine) -> Iterator[None]:
    # Truncate before each test so real commits (needed for the concurrency
    # test) don't leak state between tests.
    with engine.begin() as conn:
        table_names = ", ".join(f'"{t.name}"' for t in reversed(Base.metadata.sorted_tables))
        if table_names:
            conn.execute(text(f"TRUNCATE {table_names} RESTART IDENTITY CASCADE"))
    yield


@pytest.fixture
def db_session(session_factory: sessionmaker) -> Iterator[Session]:
    db = session_factory()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def client(session_factory: sessionmaker) -> Iterator[TestClient]:
    def _override_get_db() -> Iterator[Session]:
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    fastapi_app.dependency_overrides[get_db] = _override_get_db
    with TestClient(fastapi_app) as test_client:
        yield test_client
    fastapi_app.dependency_overrides.clear()
