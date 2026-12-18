import pytest

from apps.accounts.models import UserRole


@pytest.mark.django_db
def test_get_and_patch_profile_protects_restricted_fields(api_client, agent_user, login_user):
    _, headers = login_user(agent_user.email, "AgentStrongPassword123!")

    get_resp = api_client.get("/api/v1/profile/", **headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["username"] == agent_user.username
    assert get_resp.json()["email"] == agent_user.email

    patch_resp = api_client.patch(
        "/api/v1/profile/",
        {
            "display_name": "Novo Nome",
            "first_name": "Maria",
            "last_name": "Silva",
            "signature": "Atenciosamente, Maria",
            "ui_settings": {"sidebar_collapsed": True},
            "role": UserRole.ADMIN,
            "is_active": False,
            "email": "hijack@example.com",
            "username": "hijacked_username",
        },
        format="json",
        **headers,
    )
    assert patch_resp.status_code == 200

    agent_user.refresh_from_db()
    assert agent_user.display_name == "Novo Nome"
    assert agent_user.first_name == "Maria"
    assert agent_user.last_name == "Silva"
    assert agent_user.signature == "Atenciosamente, Maria"
    assert agent_user.ui_settings == {"sidebar_collapsed": True}
    # Restricted fields must remain unchanged
    assert agent_user.role == UserRole.AGENT
    assert agent_user.is_active is True
    assert agent_user.email == "agent@example.com"
    assert agent_user.username == "agent_user"


@pytest.mark.django_db
def test_update_availability_accepts_valid_enums_and_rejects_invalid(api_client, agent_user, login_user):
    _, headers = login_user(agent_user.email, "AgentStrongPassword123!")

    for status_value in ("ONLINE", "BUSY", "OFFLINE"):
        resp = api_client.patch(
            "/api/v1/profile/availability/",
            {"availability": status_value},
            format="json",
            **headers,
        )
        assert resp.status_code == 200
        assert resp.json()["availability"] == status_value

    bad_resp = api_client.patch(
        "/api/v1/profile/availability/",
        {"availability": "AWAY"},
        format="json",
        **headers,
    )
    assert bad_resp.status_code == 400


@pytest.mark.django_db(transaction=True)
def test_change_password_validates_current_password_and_revokes_previous_sessions(
    api_client, agent_user, login_user
):
    login_data, headers = login_user(agent_user.email, "AgentStrongPassword123!")

    wrong_current = api_client.post(
        "/api/v1/profile/change-password/",
        {
            "current_password": "WrongCurrentPassword!",
            "new_password": "NewValidPassword123!",
        },
        format="json",
        **headers,
    )
    assert wrong_current.status_code == 400

    ok_resp = api_client.post(
        "/api/v1/profile/change-password/",
        {
            "current_password": "AgentStrongPassword123!",
            "new_password": "NewValidPassword123!",
        },
        format="json",
        **headers,
    )
    assert ok_resp.status_code == 200

    # Previous sessions/tokens must be revoked
    assert api_client.get("/api/v1/profile/", **headers).status_code == 401
    assert (
        api_client.post(
            "/api/v1/auth/refresh/",
            {"refresh": login_data["refresh"]},
            format="json",
        ).status_code
        == 401
    )
