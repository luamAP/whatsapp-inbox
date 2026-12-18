import pytest

from apps.accounts.models import Team, TeamMembership


@pytest.mark.django_db
def test_admin_can_crud_teams_and_manage_members(api_client, admin_user, agent_user, login_user):
    _, admin_headers = login_user(admin_user.email, "AdminStrongPassword123!")

    create_resp = api_client.post(
        "/api/v1/teams/",
        {"name": "Infraestrutura", "description": "Redes e Servidores"},
        format="json",
        **admin_headers,
    )
    assert create_resp.status_code == 201
    team_id = create_resp.json()["id"]

    add_member_resp = api_client.post(
        f"/api/v1/teams/{team_id}/members/",
        {"user_id": agent_user.id},
        format="json",
        **admin_headers,
    )
    assert add_member_resp.status_code in (200, 201)
    assert TeamMembership.objects.filter(team_id=team_id, user=agent_user).exists()

    patch_resp = api_client.patch(
        f"/api/v1/teams/{team_id}/",
        {"description": "Redes, Servidores e Cloud"},
        format="json",
        **admin_headers,
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["description"] == "Redes, Servidores e Cloud"

    remove_member_resp = api_client.delete(
        f"/api/v1/teams/{team_id}/members/{agent_user.id}/",
        **admin_headers,
    )
    assert remove_member_resp.status_code in (200, 204)
    assert not TeamMembership.objects.filter(team_id=team_id, user=agent_user).exists()

    del_resp = api_client.delete(f"/api/v1/teams/{team_id}/", **admin_headers)
    assert del_resp.status_code in (200, 204)


@pytest.mark.django_db
def test_agent_only_sees_own_teams_and_gets_403_on_writes(api_client, agent_user, login_user):
    member_team = Team.objects.create(name="Atendimento Geral")
    other_team = Team.objects.create(name="Financeiro Restrito")
    TeamMembership.objects.create(team=member_team, user=agent_user)

    _, agent_headers = login_user(agent_user.email, "AgentStrongPassword123!")

    list_resp = api_client.get("/api/v1/teams/", **agent_headers)
    assert list_resp.status_code == 200
    body = list_resp.json()
    items = body["results"] if isinstance(body, dict) and "results" in body else body
    team_ids = {item["id"] for item in items}
    assert member_team.id in team_ids
    assert other_team.id not in team_ids

    assert api_client.get(f"/api/v1/teams/{member_team.id}/", **agent_headers).status_code == 200
    assert api_client.get(f"/api/v1/teams/{other_team.id}/", **agent_headers).status_code == 404

    # Write operations must return 403 for AGENT
    assert (
        api_client.post(
            "/api/v1/teams/",
            {"name": "Nova Equipe"},
            format="json",
            **agent_headers,
        ).status_code
        == 403
    )
    assert (
        api_client.patch(
            f"/api/v1/teams/{member_team.id}/",
            {"description": "Alterado"},
            format="json",
            **agent_headers,
        ).status_code
        == 403
    )
    assert (
        api_client.put(
            f"/api/v1/teams/{member_team.id}/",
            {"name": "Alterado"},
            format="json",
            **agent_headers,
        ).status_code
        == 403
    )
    assert api_client.delete(f"/api/v1/teams/{member_team.id}/", **agent_headers).status_code == 403
    assert (
        api_client.post(
            f"/api/v1/teams/{member_team.id}/members/",
            {"user_id": agent_user.id},
            format="json",
            **agent_headers,
        ).status_code
        == 403
    )
