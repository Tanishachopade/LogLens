"""Shared pytest fixtures.

Tests run against a real PostgreSQL (DATABASE_URL), not SQLite: later
phases rely on Postgres-only features (jsonb, tsvector, advisory locks).
"""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from loglens.api.main import app


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client
    # Overrides are global to the app, so clear them to avoid leaking
    # into the next test.
    app.dependency_overrides.clear()
