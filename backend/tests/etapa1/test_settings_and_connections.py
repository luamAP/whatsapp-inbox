import os

import pytest
import redis
from django.conf import settings
from django.db import connections


def test_test_settings_loaded():
    """Verify config.settings.test and critical environment settings are loaded."""
    assert os.environ.get("DJANGO_SETTINGS_MODULE") == "config.settings.test"
    assert settings.DEBUG is False
    assert settings.CELERY_TASK_ALWAYS_EAGER is True
    assert settings.AUTH_USER_MODEL == "accounts.User"
    assert settings.MEDIA_ROOT
    assert settings.EVOLUTION_BASE_URL
    assert isinstance(settings.ENABLE_WHATSAPP_BUTTONS, bool)


@pytest.mark.django_db
def test_postgres_connection_select_1():
    """Verify real PostgreSQL connectivity via SELECT 1."""
    with connections["default"].cursor() as cursor:
        cursor.execute("SELECT 1")
        row = cursor.fetchone()
    assert row == (1,)


def test_redis_connection_ping():
    """Verify real Redis connectivity via PING."""
    client = redis.from_url(
        settings.REDIS_URL,
        socket_connect_timeout=2,
        socket_timeout=2,
    )
    assert client.ping() is True
