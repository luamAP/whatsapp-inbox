import pytest


@pytest.mark.django_db
def test_login_by_email_returns_tokens_user_with_username_and_session_policy(api_client, agent_user):
    response = api_client.post(
        "/api/v1/auth/login/",
        {"email": agent_user.email, "password": "AgentStrongPassword123!"},
        format="json",
    )
    assert response.status_code == 200
    data = response.json()
    assert "access" in data
    assert "refresh" in data
    assert data["user"]["username"] == agent_user.username
    assert data["user"]["email"] == agent_user.email
    assert data["user"]["role"] == "AGENT"
    assert "session_policy" in data
    assert "expire_session_on_tab_close" in data["session_policy"]
    assert "session_inactivity_timeout_minutes" in data["session_policy"]


@pytest.mark.django_db
def test_login_fails_for_invalid_password_or_inactive_user(api_client, agent_user, inactive_user):
    bad_pw = api_client.post(
        "/api/v1/auth/login/",
        {"email": agent_user.email, "password": "WrongPassword!"},
        format="json",
    )
    assert bad_pw.status_code == 401

    inactive_resp = api_client.post(
        "/api/v1/auth/login/",
        {"email": inactive_user.email, "password": "InactivePassword123!"},
        format="json",
    )
    assert inactive_resp.status_code == 401


@pytest.mark.django_db
def test_refresh_rotates_tokens_and_blacklists_previous_refresh(api_client, agent_user, login_user):
    login_data, _ = login_user(agent_user.email, "AgentStrongPassword123!")
    old_refresh = login_data["refresh"]

    refresh_resp = api_client.post(
        "/api/v1/auth/refresh/",
        {"refresh": old_refresh},
        format="json",
    )
    assert refresh_resp.status_code == 200
    new_data = refresh_resp.json()
    assert "access" in new_data
    assert "refresh" in new_data
    assert new_data["refresh"] != old_refresh

    # Reusing the rotated (blacklisted) refresh token must fail
    reuse_resp = api_client.post(
        "/api/v1/auth/refresh/",
        {"refresh": old_refresh},
        format="json",
    )
    assert reuse_resp.status_code == 401


@pytest.mark.django_db
def test_logout_blacklists_refresh_and_revokes_redis_session(api_client, agent_user, login_user):
    login_data, headers = login_user(agent_user.email, "AgentStrongPassword123!")
    refresh_token = login_data["refresh"]

    logout_resp = api_client.post(
        "/api/v1/auth/logout/",
        {"refresh": refresh_token},
        format="json",
        **headers,
    )
    assert logout_resp.status_code in (200, 204)

    # Access token with revoked sid must be rejected
    profile_resp = api_client.get("/api/v1/profile/", **headers)
    assert profile_resp.status_code == 401

    # Refresh token must also be rejected
    refresh_resp = api_client.post(
        "/api/v1/auth/refresh/",
        {"refresh": refresh_token},
        format="json",
    )
    assert refresh_resp.status_code == 401


@pytest.mark.django_db
def test_public_signup_endpoints_do_not_exist(api_client):
    for path in ("/api/v1/auth/signup/", "/api/v1/auth/register/"):
        resp = api_client.post(
            path,
            {"email": "new@example.com", "username": "newuser", "password": "Password123!"},
            format="json",
        )
        assert resp.status_code == 404
