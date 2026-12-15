from pathlib import Path

import yaml

REPO_ROOT = (
    Path("/repo")
    if Path("/repo/docker-compose.yml").exists()
    else Path(__file__).resolve().parents[3]
)

EXPECTED_ENV_KEYS = {
    "BACKEND_PORT",
    "FRONTEND_PORT",
    "UVICORN_WORKERS",
    "CELERY_CONCURRENCY",
    "DJANGO_SETTINGS_MODULE",
    "SECRET_KEY",
    "DEBUG",
    "ALLOWED_HOSTS",
    "CORS_ALLOWED_ORIGINS",
    "CSRF_TRUSTED_ORIGINS",
    "POSTGRES_DB",
    "POSTGRES_USER",
    "POSTGRES_PASSWORD",
    "POSTGRES_HOST",
    "POSTGRES_PORT",
    "CONN_MAX_AGE",
    "DATABASE_URL",
    "REDIS_URL",
    "CELERY_BROKER_URL",
    "CELERY_RESULT_BACKEND",
    "EVOLUTION_BASE_URL",
    "EVOLUTION_API_KEY",
    "EVOLUTION_INSTANCE_NAME",
    "MEDIA_ROOT",
    "MAX_UPLOAD_SIZE_MB",
    "MEDIA_RETENTION_DAYS",
    "ENABLE_WHATSAPP_BUTTONS",
    "EMAIL_HOST",
    "EMAIL_PORT",
    "EMAIL_USE_TLS",
    "EMAIL_HOST_USER",
    "EMAIL_HOST_PASSWORD",
    "DEFAULT_FROM_EMAIL",
    "VITE_API_BASE_URL",
    "VITE_WS_BASE_URL",
    "VITE_PROXY_TARGET",
}

EXPECTED_SERVICES = {
    "db",
    "redis",
    "backend",
    "celery_worker",
    "celery_beat",
    "frontend",
}


def _parse_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        values[key.strip()] = val.strip()
    return values


def test_env_example_has_required_keys_and_no_real_secrets():
    """.env.example must define all expected variables with safe placeholder values."""
    env_example = REPO_ROOT / ".env.example"
    assert env_example.exists(), f"Missing {env_example}"

    parsed = _parse_env_file(env_example)
    missing = EXPECTED_ENV_KEYS - set(parsed.keys())
    assert not missing, f"Missing keys in .env.example: {sorted(missing)}"

    assert parsed["BACKEND_PORT"] == "8073"
    assert parsed["FRONTEND_PORT"] == "5173"
    assert parsed["EVOLUTION_BASE_URL"] == "http://evolution_api:8080"
    assert parsed["EMAIL_HOST"] == "mailsmtp.manaus.am.gov.br"
    assert parsed["ENABLE_WHATSAPP_BUTTONS"] == "false"

    # Zero real secrets
    assert parsed["EMAIL_HOST_PASSWORD"] == ""
    assert "change-me" in parsed["SECRET_KEY"]
    assert "change-me" in parsed["POSTGRES_PASSWORD"]
    assert "change-me" in parsed["EVOLUTION_API_KEY"]


def test_gitignore_ignores_env():
    """.gitignore must ignore .env to prevent leaking secrets."""
    gitignore = REPO_ROOT / ".gitignore"
    assert gitignore.exists(), f"Missing {gitignore}"
    lines = {line.strip() for line in gitignore.read_text(encoding="utf-8").splitlines()}
    assert ".env" in lines


def test_docker_compose_structure_and_hygiene():
    """docker-compose.yml must define 6 resilient services, networks, and no host DB/Redis binds."""
    compose_path = REPO_ROOT / "docker-compose.yml"
    assert compose_path.exists(), f"Missing {compose_path}"

    compose = yaml.safe_load(compose_path.read_text(encoding="utf-8"))
    services = compose.get("services", {})
    assert set(services.keys()) == EXPECTED_SERVICES

    for name, svc in services.items():
        assert svc.get("restart") == "unless-stopped", f"{name} missing restart: unless-stopped"
        assert "healthcheck" in svc, f"{name} missing healthcheck"
        logging_cfg = svc.get("logging", {})
        assert logging_cfg.get("driver") == "json-file", f"{name} logging driver must be json-file"
        log_opts = logging_cfg.get("options", {})
        assert "max-size" in log_opts and "max-file" in log_opts, f"{name} missing log rotation options"

    # Dedicated db and redis without host port bindings (5432/6379)
    assert not services["db"].get("ports"), "db must not bind host ports"
    assert not services["redis"].get("ports"), "redis must not bind host ports"

    backend_ports = [str(p) for p in services["backend"].get("ports", [])]
    assert any("8073" in p and ":8000" in p for p in backend_ports), (
        f"backend ports must map BACKEND_PORT 8073 -> 8000, got {backend_ports}"
    )

    frontend_ports = [str(p) for p in services["frontend"].get("ports", [])]
    assert any("5173" in p and ":5173" in p for p in frontend_ports), (
        f"frontend ports must map FRONTEND_PORT 5173 -> 5173, got {frontend_ports}"
    )

    networks = compose.get("networks", {})
    assert "inbox_internal" in networks
    assert "evolutionapi_default" in networks
    assert networks["evolutionapi_default"].get("external") is True
