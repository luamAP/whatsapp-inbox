import smtplib
from datetime import timedelta
from io import StringIO
from unittest.mock import MagicMock, patch

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password, make_password
from django.core import mail
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, transaction
from django.test import override_settings
from django.utils import timezone

from apps.accounts.models import (
    AuthSecuritySettings,
    PasswordResetCode,
    Team,
    TeamMembership,
    UserAvailability,
    UserRole,
)

User = get_user_model()


@pytest.mark.django_db
def test_user_model_fields_enums_and_case_insensitive_uniqueness():
    assert User.USERNAME_FIELD == "email"
    assert User.REQUIRED_FIELDS == ["username"]
    assert UserRole.ADMIN == "ADMIN"
    assert UserRole.AGENT == "AGENT"
    assert UserAvailability.ONLINE == "ONLINE"
    assert UserAvailability.BUSY == "BUSY"
    assert UserAvailability.OFFLINE == "OFFLINE"

    user = User.objects.create_user(
        email="Agent.One@Example.COM",
        username="AgentOne",
        password="StrongPassword123!",
    )
    assert user.role == UserRole.AGENT
    assert user.availability == UserAvailability.OFFLINE
    assert user.ui_settings == {}

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            User.objects.create_user(
                email="agent.one@example.com",
                username="other_user",
                password="StrongPassword123!",
            )

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            User.objects.create_user(
                email="other@example.com",
                username="agentone",
                password="StrongPassword123!",
            )


@pytest.mark.django_db
def test_user_manager_superuser_and_etapa1_create_user_compat():
    superuser = User.objects.create_superuser(
        email="root@example.com",
        username="rootadmin",
        password="RootPassword123!",
    )
    assert superuser.role == UserRole.ADMIN
    assert superuser.is_staff is True
    assert superuser.is_superuser is True
    assert superuser.is_active is True

    compat_user = User.objects.create_user(
        username="etapa1_compat",
        password="CompatPassword123!",
    )
    assert compat_user.username == "etapa1_compat"
    assert compat_user.email == "etapa1_compat@local.invalid"


@pytest.mark.django_db
def test_auth_security_settings_singleton_and_min_timeout_constraint():
    settings_obj = AuthSecuritySettings.objects.create(
        expire_session_on_tab_close=True,
        session_inactivity_timeout_minutes=15,
    )
    assert settings_obj.singleton_key == 1

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            AuthSecuritySettings.objects.create(
                singleton_key=1,
                session_inactivity_timeout_minutes=10,
            )

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            AuthSecuritySettings.objects.filter(pk=settings_obj.pk).update(
                session_inactivity_timeout_minutes=4
            )


@pytest.mark.django_db
def test_password_reset_code_and_team_constraints(agent_user):
    raw_code = "123456"
    reset_code = PasswordResetCode.objects.create(
        user=agent_user,
        code_hash=make_password(raw_code),
        expires_at=timezone.now() + timedelta(minutes=15),
    )
    assert reset_code.code_hash != raw_code
    assert check_password(raw_code, reset_code.code_hash)
    assert reset_code.attempts == 0
    assert reset_code.max_attempts == 5

    team = Team.objects.create(name="Suporte N1", description="Atendimento inicial")
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            Team.objects.create(name="suporte n1")

    TeamMembership.objects.create(team=team, user=agent_user)
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            TeamMembership.objects.create(team=team, user=agent_user)


@pytest.mark.django_db
def test_create_initial_admin_command_idempotent_and_reset_password():
    out = StringIO()
    call_command(
        "create_initial_admin",
        "--email",
        "bootstrap@example.com",
        "--username",
        "bootstrap_admin",
        "--password",
        "InitialAdminPass123!",
        "--display-name",
        "Admin Inicial",
        stdout=out,
    )
    user = User.objects.get(email="bootstrap@example.com")
    assert user.username == "bootstrap_admin"
    assert user.role == UserRole.ADMIN
    assert user.is_active is True
    assert user.check_password("InitialAdminPass123!")

    # Re-run without --reset-password should be idempotent
    call_command(
        "create_initial_admin",
        "--email",
        "bootstrap@example.com",
        "--username",
        "bootstrap_admin",
        "--password",
        "DifferentPass123!",
        stdout=out,
    )
    user.refresh_from_db()
    assert user.check_password("InitialAdminPass123!")

    # Re-run with --reset-password should update password
    call_command(
        "create_initial_admin",
        "--email",
        "bootstrap@example.com",
        "--username",
        "bootstrap_admin",
        "--password",
        "UpdatedAdminPass123!",
        "--reset-password",
        stdout=out,
    )
    user.refresh_from_db()
    assert user.check_password("UpdatedAdminPass123!")


@pytest.mark.django_db
def test_create_initial_admin_requires_credentials_without_hardcoded_password(monkeypatch):
    monkeypatch.delenv("INITIAL_ADMIN_EMAIL", raising=False)
    monkeypatch.delenv("INITIAL_ADMIN_USERNAME", raising=False)
    monkeypatch.delenv("INITIAL_ADMIN_PASSWORD", raising=False)

    with pytest.raises(CommandError):
        call_command("create_initial_admin")


def test_smtp_connection_command_unit_with_locmem_and_mock():
    out = StringIO()
    mock_connection = MagicMock()
    with patch("apps.accounts.management.commands.test_smtp_connection.get_connection", return_value=mock_connection):
        call_command("test_smtp_connection", "--check-only", stdout=out)
        mock_connection.open.assert_called_once()
        mock_connection.close.assert_called_once()

    mail.outbox.clear()
    call_command("test_smtp_connection", "--to", "dest@example.com", stdout=out)
    assert len(mail.outbox) == 1
    assert "dest@example.com" in mail.outbox[0].to


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend",
    EMAIL_HOST="mailsmtp.manaus.am.gov.br",
    EMAIL_PORT=587,
    EMAIL_USE_TLS=True,
    EMAIL_HOST_USER="noreply@manaus.am.gov.br",
    EMAIL_HOST_PASSWORD="",
    DEFAULT_FROM_EMAIL="noreply@manaus.am.gov.br",
)
def test_smtp_connection_check_only_rejects_missing_password_on_smtp_backend():
    mock_connection = MagicMock()
    with patch(
        "apps.accounts.management.commands.test_smtp_connection.get_connection",
        return_value=mock_connection,
    ):
        with pytest.raises(CommandError):
            call_command("test_smtp_connection", "--check-only")
    mock_connection.open.assert_not_called()


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend",
    EMAIL_HOST="mailsmtp.manaus.am.gov.br",
    EMAIL_PORT=587,
    EMAIL_USE_TLS=True,
    EMAIL_HOST_USER="",
    EMAIL_HOST_PASSWORD="",
    DEFAULT_FROM_EMAIL="noreply@manaus.am.gov.br",
)
def test_smtp_connection_check_only_allows_unauthenticated_when_explicit_flag():
    out = StringIO()
    mock_connection = MagicMock()
    with patch(
        "apps.accounts.management.commands.test_smtp_connection.get_connection",
        return_value=mock_connection,
    ):
        call_command("test_smtp_connection", "--check-only", "--allow-unauthenticated", stdout=out)

    mock_connection.open.assert_called_once()
    mock_connection.close.assert_called_once()
    assert "SEM autenticação" in out.getvalue()


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend",
    EMAIL_HOST="mailsmtp.manaus.am.gov.br",
    EMAIL_PORT=587,
    EMAIL_USE_TLS=True,
    EMAIL_HOST_USER="noreply@manaus.am.gov.br",
    EMAIL_HOST_PASSWORD="SuperSecretSmtpPassword123!",
    DEFAULT_FROM_EMAIL="noreply@manaus.am.gov.br",
)
def test_smtp_connection_check_only_succeeds_with_auth_configured():
    out = StringIO()
    mock_connection = MagicMock()
    with patch(
        "apps.accounts.management.commands.test_smtp_connection.get_connection",
        return_value=mock_connection,
    ):
        call_command("test_smtp_connection", "--check-only", stdout=out)

    mock_connection.open.assert_called_once()
    mock_connection.close.assert_called_once()
    output = out.getvalue()
    assert "SuperSecretSmtpPassword123!" not in output


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend",
    EMAIL_HOST="mailsmtp.manaus.am.gov.br",
    EMAIL_PORT=587,
    EMAIL_USE_TLS=True,
    EMAIL_HOST_USER="noreply@manaus.am.gov.br",
    EMAIL_HOST_PASSWORD="SuperSecretSmtpPassword123!",
    DEFAULT_FROM_EMAIL="noreply@manaus.am.gov.br",
)
def test_smtp_connection_send_converts_smtp_errors_to_command_error():
    with patch(
        "apps.accounts.management.commands.test_smtp_connection.send_mail",
        side_effect=smtplib.SMTPRecipientsRefused({"dest@example.com": (550, b"User unknown")}),
    ):
        with pytest.raises(CommandError) as exc_info:
            call_command("test_smtp_connection", "--to", "dest@example.com")
        assert "SuperSecretSmtpPassword123!" not in str(exc_info.value)

    with patch(
        "apps.accounts.management.commands.test_smtp_connection.send_mail",
        side_effect=smtplib.SMTPAuthenticationError(535, b"5.7.8 Authentication failed"),
    ):
        with pytest.raises(CommandError) as exc_info:
            call_command("test_smtp_connection", "--to", "dest@example.com")
        assert "SuperSecretSmtpPassword123!" not in str(exc_info.value)
