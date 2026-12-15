import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command

from apps.accounts.models import User


EXPECTED_LOCAL_APPS = [
    "apps.core",
    "apps.accounts",
    "apps.contacts",
    "apps.whatsapp",
    "apps.conversations",
    "apps.realtime",
    "apps.reports",
]


def test_auth_user_model_and_accounts_user():
    """AUTH_USER_MODEL must point to accounts.User with expected db_table."""
    assert settings.AUTH_USER_MODEL == "accounts.User"
    assert get_user_model() is User
    assert User._meta.db_table == "accounts_user"


def test_seven_local_apps_installed():
    """All 7 local apps must be registered in INSTALLED_APPS."""
    for app_path in EXPECTED_LOCAL_APPS:
        assert app_path in settings.INSTALLED_APPS


def test_django_system_check_passes():
    """manage.py check must complete without errors."""
    call_command("check")


@pytest.mark.django_db
def test_no_pending_migrations():
    """manage.py makemigrations --check --dry-run must report no pending migrations."""
    call_command("makemigrations", check=True, dry_run=True)
