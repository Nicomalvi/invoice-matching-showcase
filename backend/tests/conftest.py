"""Shared test database.

By default each test gets a fresh in-memory SQLite database. Set TEST_DATABASE_URL to a
PostgreSQL URL to run the same tests against Postgres (the database used on Render):

    TEST_DATABASE_URL=postgresql://user:password@localhost/invoices_test python -m pytest

The Postgres database is emptied before every test, so never point it at real data.
"""
import os

import pytest
from sqlalchemy.pool import StaticPool

from app.db.database import Base, create_schema, make_engine


@pytest.fixture
def db_engine():
    url = os.getenv("TEST_DATABASE_URL")
    if url:
        engine = make_engine(url)
        Base.metadata.drop_all(engine)
    else:
        # StaticPool + check_same_thread: one in-memory database shared by every thread,
        # because TestClient runs the endpoints in another thread.
        from sqlalchemy import create_engine

        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    create_schema(engine)
    yield engine
    engine.dispose()
