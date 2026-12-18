# Mapa Secundário — `backend/tests/`

Voltar ao mapa pai: [`../MAP.md`](../MAP.md)

---

## Suítes `pytest` por Etapa

### `etapa1/` (`17` testes)

| Arquivo | Cobertura |
|---|---|
| [`etapa1/__init__.py`](etapa1/__init__.py) | Pacote de testes da Etapa 1. |
| [`etapa1/conftest.py`](etapa1/conftest.py) | Fixtures compartilhadas (`api_client` DRF). |
| [`etapa1/test_settings_and_connections.py`](etapa1/test_settings_and_connections.py) | Carregamento de `config.settings.test`, settings críticas e conexões reais PostgreSQL (`SELECT 1`) / Redis (`PING`). |
| [`etapa1/test_healthcheck.py`](etapa1/test_healthcheck.py) | `GET /api/health/` retornando HTTP `200` (`ok`) e HTTP `503` (`degraded`) em falhas simuladas de DB/Redis. |
| [`etapa1/test_core_poo.py`](etapa1/test_core_poo.py) | `BaseService` (commit + `register_post_commit` e rollback em exceção), `TimeStampedModel` e hierarquia `DomainError`. |
| [`etapa1/test_accounts_and_apps.py`](etapa1/test_accounts_and_apps.py) | `AUTH_USER_MODEL == "accounts.User"`, 7 apps em `INSTALLED_APPS`, `manage.py check` e `makemigrations --check --dry-run`. |
| [`etapa1/test_infra_hygiene.py`](etapa1/test_infra_hygiene.py) | Integridade de `.env.example`, `.gitignore` e `docker-compose.yml` (6 serviços, `BACKEND_PORT=8073`, sem bind `5432`/`6379`, rede `evolutionapi_default`). |
| [`etapa1/`](etapa1/MAP.md) | Subpasta com mapa secundário local. |
| [`etapa2/`](etapa2/MAP.md) | Subpasta com mapa secundário local. |
