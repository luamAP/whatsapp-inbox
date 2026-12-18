import importlib

import pytest
from django.test import override_settings
from django.urls import clear_url_caches

import config.urls as root_urls


def _reload_urls():
    clear_url_caches()
    importlib.reload(root_urls)


@pytest.mark.django_db
def test_openapi_schema_and_docs_accessible_in_dev_mode(api_client):
    with override_settings(DEBUG=True, ENABLE_API_DOCS=True):
        _reload_urls()
        schema_resp = api_client.get("/api/schema/")
        assert schema_resp.status_code == 200

        docs_resp = api_client.get("/api/docs/")
        assert docs_resp.status_code == 200

        redoc_resp = api_client.get("/api/redoc/")
        assert redoc_resp.status_code == 200


@pytest.mark.django_db
def test_openapi_docs_disabled_in_production_by_default(api_client, admin_user, login_user):
    _, admin_headers = login_user(admin_user.email, "AdminStrongPassword123!")

    with override_settings(DEBUG=False, ENABLE_API_DOCS=False):
        _reload_urls()
        assert api_client.get("/api/schema/", **admin_headers).status_code == 404
        assert api_client.get("/api/docs/", **admin_headers).status_code == 404


@pytest.mark.django_db
def test_openapi_docs_restricted_to_admin_when_enabled_in_production(
    api_client, admin_user, agent_user, login_user
):
    _, agent_headers = login_user(agent_user.email, "AgentStrongPassword123!")
    _, admin_headers = login_user(admin_user.email, "AdminStrongPassword123!")

    with override_settings(DEBUG=False, ENABLE_API_DOCS=True):
        _reload_urls()
        assert api_client.get("/api/schema/").status_code == 401
        assert api_client.get("/api/schema/", **agent_headers).status_code == 403
        assert api_client.get("/api/schema/", **admin_headers).status_code == 200
        assert api_client.get("/api/docs/", **admin_headers).status_code == 200

    _reload_urls()
