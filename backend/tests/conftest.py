import os
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.database.base import Base
from app.database.session import get_db
from app.main import create_app


def _postgres_test_url() -> str | None:
    """Return TEST_DATABASE_URL after refusing anything that is not clearly a test database.

    The suite creates and DROPS every table in the target database, so it must never be pointed
    at a development or production database by accident.
    """
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        return None
    parsed = make_url(url)
    if not parsed.get_backend_name() == "postgresql":
        pytest.exit(f"TEST_DATABASE_URL must be a PostgreSQL URL (got '{parsed.get_backend_name()}').", returncode=2)
    if "test" not in (parsed.database or "").lower():
        pytest.exit(
            f"Refusing to run: TEST_DATABASE_URL database '{parsed.database}' does not contain 'test'. "
            "The test suite creates and drops ALL tables in that database.",
            returncode=2,
        )
    return url


def _wipe_postgres(engine) -> None:
    """Remove every Planova table (and Alembic's version table) from a PostgreSQL test database."""
    Base.metadata.drop_all(bind=engine)
    with engine.begin() as connection:
        connection.execute(text("DROP TABLE IF EXISTS alembic_version"))


@pytest.fixture()
def postgres_url() -> str:
    """URL of the PostgreSQL test database; skips tests that need one when it is not configured."""
    url = _postgres_test_url()
    if url is None:
        pytest.skip("requires PostgreSQL: set TEST_DATABASE_URL (database name must contain 'test')")
    return url


@pytest.fixture()
def postgres_engine(postgres_url: str):
    """Engine for the PostgreSQL test database, emptied before and after the test."""
    engine = create_engine(postgres_url)
    _wipe_postgres(engine)
    try:
        yield engine
    finally:
        _wipe_postgres(engine)
        engine.dispose()


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """Provide an isolated database session.

    Default: a fresh in-memory SQLite database (fast, deterministic).
    Opt-in: set TEST_DATABASE_URL to a PostgreSQL test database to run the same suite on PostgreSQL.
    """
    postgres_url_value = _postgres_test_url()
    if postgres_url_value:
        engine = create_engine(postgres_url_value)
        _wipe_postgres(engine)  # start clean even if a previous run crashed
    else:
        engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )

        # Enforce SQLite foreign keys and check constraints during tests
        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient wired to the isolated test database session."""
    app = create_app()

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
