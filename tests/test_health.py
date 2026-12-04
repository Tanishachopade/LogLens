from collections.abc import Iterator
from typing import NoReturn

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from loglens.api.main import app
from loglens.db.session import get_session


def test_health_ok_when_database_reachable(client: TestClient) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


class _BrokenSession:
    """Stands in for a Session whose database connection is down."""

    def execute(self, *_args: object, **_kwargs: object) -> NoReturn:
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))


def _broken_session() -> Iterator[_BrokenSession]:
    yield _BrokenSession()


def test_health_returns_503_when_database_unreachable(client: TestClient) -> None:
    app.dependency_overrides[get_session] = _broken_session

    response = client.get("/health")

    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "database": "unreachable"}
