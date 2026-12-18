from collections.abc import Callable
from typing import Any

import pytest
import redis
from django.conf import settings
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.accounts.models import UserRole

User = get_user_model()


def _clear_auth_redis_keys(client: redis.Redis) -> None:
    """Remove session activity keys created during Etapa 2 tests."""
    for pattern in ("auth:session:*", "auth:user:sessions:*"):
        keys = list(client.scan_iter(match=pattern))
        if keys:
            client.delete(*keys)


@pytest.fixture
def redis_client() -> redis.Redis:
    """Return a Redis client connected to settings.REDIS_URL."""
    return redis.Redis.from_url(settings.REDIS_URL, decode_responses=True)


@pytest.fixture(autouse=True)
def clean_auth_redis_keys(redis_client: redis.Redis):
    """Ensure Redis auth session keys are clean before and after each test."""
    _clear_auth_redis_keys(redis_client)
    yield
    _clear_auth_redis_keys(redis_client)


@pytest.fixture
def api_client() -> APIClient:
    """Return an unauthenticated DRF APIClient instance."""
    return APIClient()


@pytest.fixture
def admin_user(db) -> Any:
    """Create and return an active ADMIN user."""
    return User.objects.create_user(
        email="admin@example.com",
        username="admin_user",
        password="AdminStrongPassword123!",
        role=UserRole.ADMIN,
        display_name="Administrador",
        is_active=True,
    )


@pytest.fixture
def agent_user(db) -> Any:
    """Create and return an active AGENT user."""
    return User.objects.create_user(
        email="agent@example.com",
        username="agent_user",
        password="AgentStrongPassword123!",
        role=UserRole.AGENT,
        display_name="Atendente",
        is_active=True,
    )


@pytest.fixture
def inactive_user(db) -> Any:
    """Create and return an inactive AGENT user."""
    return User.objects.create_user(
        email="inactive@example.com",
        username="inactive_user",
        password="InactivePassword123!",
        role=UserRole.AGENT,
        is_active=False,
    )


@pytest.fixture
def login_user(api_client: APIClient) -> Callable[[str, str], tuple[dict[str, Any], dict[str, str]]]:
    """Authenticate a user via /api/v1/auth/login/ and return (payload, auth_headers)."""

    def _login(email: str, password: str) -> tuple[dict[str, Any], dict[str, str]]:
        response = api_client.post(
            "/api/v1/auth/login/",
            {"email": email, "password": password},
            format="json",
        )
        assert response.status_code == 200, f"Login failed: {response.status_code} {response.content}"
        data = response.json()
        headers = {"HTTP_AUTHORIZATION": f"Bearer {data['access']}"}
        return data, headers

    return _login
