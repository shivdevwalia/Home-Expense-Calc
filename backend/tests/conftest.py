"""Real PostgreSQL integration tests isolate synthetic records in a disposable schema."""

import os
import uuid

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.core.db import get_db, get_stream_db
from app.main import app
from app.models import Base


@pytest.fixture
def postgres():
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to a local disposable PostgreSQL test connection")
    parsed = make_url(url)
    if parsed.host not in {"localhost", "127.0.0.1"}:
        pytest.fail("Integration fixture refuses non-local PostgreSQL")
    schema = "test_" + uuid.uuid4().hex
    admin = create_engine(url, connect_args={"connect_timeout": 5})
    with admin.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    engine = create_engine(
        url, connect_args={"connect_timeout": 5, "options": f"-csearch_path={schema}"}
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    def override():
        with factory() as db:
            try:
                yield db
                db.commit()
            except Exception:
                db.rollback()
                raise

    app.dependency_overrides[get_db] = override
    app.dependency_overrides[get_stream_db] = override
    try:
        yield factory
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
        # Only this generated UUID schema is removed; never public/application tables.
        assert schema.startswith("test_") and len(schema) == 37
        with admin.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()
