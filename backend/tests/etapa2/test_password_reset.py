import re
from datetime import timedelta

import pytest
from django.core import mail
from django.utils import timezone

from apps.accounts.models import PasswordResetCode


def _extract_reset_code(email_body: str) -> str:
    match = re.search(r"\b(\d{6})\b", email_body)
    assert match is not None, f"6-digit reset code not found in email body: {email_body}"
    return match.group(1)


@pytest.mark.django_db(transaction=True)
def test_password_reset_request_is_anti_enumeration_and_sends_locmem_email(
    api_client, agent_user, inactive_user
):
    mail.outbox.clear()

    # Non-existent email returns generic 200 without sending email
    missing_resp = api_client.post(
        "/api/v1/auth/password-reset/",
        {"email": "nonexistent@example.com"},
        format="json",
    )
    assert missing_resp.status_code == 200
    assert len(mail.outbox) == 0

    # Inactive user returns generic 200 without sending email
    inactive_resp = api_client.post(
        "/api/v1/auth/password-reset/",
        {"email": inactive_user.email},
        format="json",
    )
    assert inactive_resp.status_code == 200
    assert len(mail.outbox) == 0

    # Active user returns generic 200 and sends 6-digit code via locmem.EmailBackend
    active_resp = api_client.post(
        "/api/v1/auth/password-reset/",
        {"email": agent_user.email},
        format="json",
    )
    assert active_resp.status_code == 200
    assert len(mail.outbox) == 1
    assert agent_user.email in mail.outbox[0].to

    code_record = PasswordResetCode.objects.get(user=agent_user)
    raw_code = _extract_reset_code(mail.outbox[0].body)
    assert code_record.code_hash != raw_code


@pytest.mark.django_db(transaction=True)
def test_password_reset_cooldown_and_invalidates_previous_codes(api_client, agent_user):
    mail.outbox.clear()

    resp1 = api_client.post(
        "/api/v1/auth/password-reset/",
        {"email": agent_user.email},
        format="json",
    )
    assert resp1.status_code == 200
    assert len(mail.outbox) == 1
    first_record = PasswordResetCode.objects.get(user=agent_user)

    # Immediate resend within cooldown should not send a second email
    resp2 = api_client.post(
        "/api/v1/auth/password-reset/",
        {"email": agent_user.email},
        format="json",
    )
    assert resp2.status_code == 200
    assert len(mail.outbox) == 1

    # Simulate cooldown elapsed
    PasswordResetCode.objects.filter(pk=first_record.pk).update(
        created_at=timezone.now() - timedelta(seconds=120)
    )
    resp3 = api_client.post(
        "/api/v1/auth/password-reset/",
        {"email": agent_user.email},
        format="json",
    )
    assert resp3.status_code == 200
    assert len(mail.outbox) == 2

    first_record.refresh_from_db()
    assert first_record.invalidated_at is not None


@pytest.mark.django_db(transaction=True)
def test_password_reset_verify_and_max_attempts_lockout(api_client, agent_user):
    mail.outbox.clear()
    api_client.post("/api/v1/auth/password-reset/", {"email": agent_user.email}, format="json")
    raw_code = _extract_reset_code(mail.outbox[0].body)

    # Valid verify returns 200 without consuming used_at
    verify_ok = api_client.post(
        "/api/v1/auth/password-reset/verify/",
        {"email": agent_user.email, "code": raw_code},
        format="json",
    )
    assert verify_ok.status_code == 200
    assert verify_ok.json().get("valid") is True
    record = PasswordResetCode.objects.get(user=agent_user)
    assert record.used_at is None

    # Exhaust max_attempts (5) with wrong code
    wrong_code = "000000" if raw_code != "000000" else "999999"
    for _ in range(5):
        resp = api_client.post(
            "/api/v1/auth/password-reset/verify/",
            {"email": agent_user.email, "code": wrong_code},
            format="json",
        )
        assert resp.status_code == 400

    record.refresh_from_db()
    assert record.attempts >= record.max_attempts
    assert record.invalidated_at is not None

    # Even the previously valid code is now rejected
    verify_after_lockout = api_client.post(
        "/api/v1/auth/password-reset/verify/",
        {"email": agent_user.email, "code": raw_code},
        format="json",
    )
    assert verify_after_lockout.status_code == 400


@pytest.mark.django_db(transaction=True)
def test_password_reset_confirm_updates_password_single_use_and_revokes_sessions(
    api_client, agent_user, login_user
):
    login_data, headers = login_user(agent_user.email, "AgentStrongPassword123!")

    mail.outbox.clear()
    api_client.post("/api/v1/auth/password-reset/", {"email": agent_user.email}, format="json")
    raw_code = _extract_reset_code(mail.outbox[0].body)

    confirm_resp = api_client.post(
        "/api/v1/auth/password-reset/confirm/",
        {
            "email": agent_user.email,
            "code": raw_code,
            "new_password": "BrandNewPassword123!",
        },
        format="json",
    )
    assert confirm_resp.status_code == 200

    record = PasswordResetCode.objects.get(user=agent_user)
    assert record.used_at is not None

    # Single-use: reusing the same code must fail
    reuse_resp = api_client.post(
        "/api/v1/auth/password-reset/confirm/",
        {
            "email": agent_user.email,
            "code": raw_code,
            "new_password": "AnotherPassword123!",
        },
        format="json",
    )
    assert reuse_resp.status_code == 400

    # Previous access and refresh tokens must be revoked
    assert api_client.get("/api/v1/profile/", **headers).status_code == 401
    assert (
        api_client.post(
            "/api/v1/auth/refresh/",
            {"refresh": login_data["refresh"]},
            format="json",
        ).status_code
        == 401
    )

    # New password works for login
    new_login = api_client.post(
        "/api/v1/auth/login/",
        {"email": agent_user.email, "password": "BrandNewPassword123!"},
        format="json",
    )
    assert new_login.status_code == 200
