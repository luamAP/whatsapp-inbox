import pytest
from django.contrib.auth import get_user_model

from apps.accounts.models import UserRole

User = get_user_model()


@pytest.mark.django_db
def test_agent_role_receives_403_on_all_agents_endpoints(api_client, admin_user, agent_user, login_user):
    _, agent_headers = login_user(agent_user.email, "AgentStrongPassword123!")

    assert api_client.get("/api/v1/agents/", **agent_headers).status_code == 403
    assert api_client.get(f"/api/v1/agents/{admin_user.id}/", **agent_headers).status_code == 403
    assert (
        api_client.post(
            "/api/v1/agents/",
            {
                "email": "new@example.com",
                "username": "new_agent",
                "password": "Password123!",
            },
            format="json",
            **agent_headers,
        ).status_code
        == 403
    )
    assert (
        api_client.patch(
            f"/api/v1/agents/{agent_user.id}/",
            {"display_name": "Nope"},
            format="json",
            **agent_headers,
        ).status_code
        == 403
    )
    assert api_client.delete(f"/api/v1/agents/{agent_user.id}/", **agent_headers).status_code == 403
    assert api_client.post(f"/api/v1/agents/{agent_user.id}/activate/", **agent_headers).status_code == 403
    assert api_client.post(f"/api/v1/agents/{agent_user.id}/deactivate/", **agent_headers).status_code == 403


@pytest.mark.django_db(transaction=True)
def test_admin_crud_and_deactivation_revokes_user_sessions(api_client, admin_user, agent_user, login_user):
    _, admin_headers = login_user(admin_user.email, "AdminStrongPassword123!")
    agent_login, agent_headers = login_user(agent_user.email, "AgentStrongPassword123!")

    # Create agent
    create_resp = api_client.post(
        "/api/v1/agents/",
        {
            "email": "created.agent@example.com",
            "username": "created_agent",
            "password": "CreatedPass123!",
            "display_name": "Agente Criado",
            "role": UserRole.AGENT,
        },
        format="json",
        **admin_headers,
    )
    assert create_resp.status_code == 201
    created_id = create_resp.json()["id"]

    # Update agent
    patch_resp = api_client.patch(
        f"/api/v1/agents/{created_id}/",
        {"display_name": "Agente Atualizado"},
        format="json",
        **admin_headers,
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["display_name"] == "Agente Atualizado"

    # Deactivate existing agent_user and verify immediate session/token revocation
    deact_resp = api_client.post(f"/api/v1/agents/{agent_user.id}/deactivate/", **admin_headers)
    assert deact_resp.status_code == 200
    agent_user.refresh_from_db()
    assert agent_user.is_active is False

    assert api_client.get("/api/v1/profile/", **agent_headers).status_code == 401
    assert (
        api_client.post(
            "/api/v1/auth/refresh/",
            {"refresh": agent_login["refresh"]},
            format="json",
        ).status_code
        == 401
    )

    # Reactivate
    act_resp = api_client.post(f"/api/v1/agents/{agent_user.id}/activate/", **admin_headers)
    assert act_resp.status_code == 200
    agent_user.refresh_from_db()
    assert agent_user.is_active is True


@pytest.mark.django_db
def test_cannot_deactivate_or_demote_last_active_admin(api_client, admin_user, login_user):
    _, admin_headers = login_user(admin_user.email, "AdminStrongPassword123!")

    deact_resp = api_client.post(f"/api/v1/agents/{admin_user.id}/deactivate/", **admin_headers)
    assert deact_resp.status_code == 400
    assert deact_resp.json()["code"] == "last_admin_protected"

    del_resp = api_client.delete(f"/api/v1/agents/{admin_user.id}/", **admin_headers)
    assert del_resp.status_code == 400
    assert del_resp.json()["code"] == "last_admin_protected"

    demote_resp = api_client.patch(
        f"/api/v1/agents/{admin_user.id}/",
        {"role": UserRole.AGENT},
        format="json",
        **admin_headers,
    )
    assert demote_resp.status_code == 400
    assert demote_resp.json()["code"] == "last_admin_protected"

    admin_user.refresh_from_db()
    assert admin_user.is_active is True
    assert admin_user.role == UserRole.ADMIN
