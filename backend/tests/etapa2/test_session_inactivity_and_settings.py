import jwt
import pytest
from django.conf import settings


def _extract_sid(access_token: str) -> str:
    payload = jwt.decode(access_token, settings.SECRET_KEY, algorithms=["HS256"])
    return payload["sid"]


@pytest.mark.django_db
def test_login_creates_redis_session_and_authenticated_request_renews_ttl(
    api_client, agent_user, login_user, redis_client
):
    login_data, headers = login_user(agent_user.email, "AgentStrongPassword123!")
    sid = _extract_sid(login_data["access"])
    session_key = f"auth:session:active:{sid}"
    user_sessions_key = f"auth:user:sessions:{agent_user.id}"

    assert redis_client.get(session_key) == str(agent_user.id)
    assert redis_client.sismember(user_sessions_key, sid)

    # Simulate TTL decay and verify authenticated request slides TTL back up
    redis_client.expire(session_key, 30)
    assert redis_client.ttl(session_key) <= 30

    resp = api_client.get("/api/v1/profile/", **headers)
    assert resp.status_code == 200
    assert redis_client.ttl(session_key) > 30


@pytest.mark.django_db
def test_expired_redis_session_rejects_access_and_refresh_with_inactivity_code(
    api_client, agent_user, login_user, redis_client
):
    login_data, headers = login_user(agent_user.email, "AgentStrongPassword123!")
    sid = _extract_sid(login_data["access"])
    redis_client.delete(f"auth:session:active:{sid}")

    profile_resp = api_client.get("/api/v1/profile/", **headers)
    assert profile_resp.status_code == 401
    profile_body = profile_resp.json()
    assert profile_body.get("code") == "session_inactivity_expired" or (
        isinstance(profile_body.get("detail"), dict)
        and profile_body["detail"].get("code") == "session_inactivity_expired"
    )

    refresh_resp = api_client.post(
        "/api/v1/auth/refresh/",
        {"refresh": login_data["refresh"]},
        format="json",
    )
    assert refresh_resp.status_code == 401
    refresh_body = refresh_resp.json()
    assert refresh_body.get("code") == "session_inactivity_expired" or (
        isinstance(refresh_body.get("detail"), dict)
        and refresh_body["detail"].get("code") == "session_inactivity_expired"
    )


@pytest.mark.django_db
def test_auth_security_settings_rbac_and_validation(api_client, admin_user, agent_user, login_user):
    _, agent_headers = login_user(agent_user.email, "AgentStrongPassword123!")
    _, admin_headers = login_user(admin_user.email, "AdminStrongPassword123!")

    # AGENT receives 403 on GET and PATCH
    assert api_client.get("/api/v1/auth/settings/", **agent_headers).status_code == 403
    assert (
        api_client.patch(
            "/api/v1/auth/settings/",
            {"expire_session_on_tab_close": True},
            format="json",
            **agent_headers,
        ).status_code
        == 403
    )

    # ADMIN can read and update settings
    get_resp = api_client.get("/api/v1/auth/settings/", **admin_headers)
    assert get_resp.status_code == 200

    invalid_resp = api_client.patch(
        "/api/v1/auth/settings/",
        {"session_inactivity_timeout_minutes": 4},
        format="json",
        **admin_headers,
    )
    assert invalid_resp.status_code == 400

    patch_resp = api_client.patch(
        "/api/v1/auth/settings/",
        {
            "expire_session_on_tab_close": True,
            "session_inactivity_timeout_minutes": 20,
        },
        format="json",
        **admin_headers,
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["expire_session_on_tab_close"] is True
    assert patch_resp.json()["session_inactivity_timeout_minutes"] == 20
