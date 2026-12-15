import pytest
import redis
from django.db import OperationalError, connections


@pytest.mark.django_db
def test_healthcheck_ok(api_client):
    """GET /api/health/ returns 200 when PostgreSQL and Redis are healthy."""
    response = api_client.get("/api/health/")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "services": {
            "database": "ok",
            "redis": "ok",
        },
    }


@pytest.mark.django_db
def test_healthcheck_database_failure_returns_503(api_client, monkeypatch):
    """GET /api/health/ returns 503 degraded when PostgreSQL check fails."""

    def failing_cursor(*args, **kwargs):
        raise OperationalError("Simulated database outage")

    monkeypatch.setattr(connections["default"], "cursor", failing_cursor)

    response = api_client.get("/api/health/")
    assert response.status_code == 503
    data = response.json()
    assert data["status"] == "degraded"
    assert data["services"]["database"] == "error"
    assert data["services"]["redis"] == "ok"


@pytest.mark.django_db
def test_healthcheck_redis_failure_returns_503(api_client, monkeypatch):
    """GET /api/health/ returns 503 degraded when Redis check fails."""

    class FailingRedisClient:
        def ping(self):
            raise redis.RedisError("Simulated Redis outage")

    monkeypatch.setattr(redis, "from_url", lambda *args, **kwargs: FailingRedisClient())

    response = api_client.get("/api/health/")
    assert response.status_code == 503
    data = response.json()
    assert data["status"] == "degraded"
    assert data["services"]["database"] == "ok"
    assert data["services"]["redis"] == "error"
