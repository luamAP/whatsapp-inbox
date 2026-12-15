# REPORT — v1 / Etapa 1: Infraestrutura Docker, Projeto Base e Pipeline de Testes

**Versão:** `v1`  
**Etapa:** `etapa1`  
**Status:** `Concluído`  
**Fontes de Referência:** [`SPEC.md`](SPEC.md), [`DECISIONS.md`](DECISIONS.md) e [`AGENTS.md`](../../../../AGENTS.md)

---

## 1. Resumo do Que Foi Implementado

1. **Orquestração Docker e Variáveis de Ambiente:**
   - Criado [`docker-compose.yml`](../../../../docker-compose.yml) com 6 serviços (`db`, `redis`, `backend`, `celery_worker`, `celery_beat`, `frontend`), todos com `restart: unless-stopped`, rotação de logs (`json-file`, `max-size: "10m"`, `max-file: "3"`), `healthcheck` ativo, volumes persistentes (`postgres_data`, `redis_data`, `media_data`) e redes `inbox_internal` (`bridge`) + `evolutionapi_default` (`external: true`).
   - Criado [`.env.example`](../../../../.env.example) completo e sem segredos reais (`BACKEND_PORT=8073`, `FRONTEND_PORT=5173`, `UVICORN_WORKERS=2`, `CELERY_CONCURRENCY=4`, `CONN_MAX_AGE=60`, SMTP Zimbra e Evolution API).
   - Mantidos `db` (`postgres:16-alpine`) e `redis` (`redis:7-alpine`) dedicados na rede interna sem bind nas portas `5432`/`6379` do host.

2. **Backend Django (`backend/`):**
   - Configurado `Dockerfile` (`python:3.12-slim`), `requirements.txt` (Django `>=5.1,<5.2`, DRF, Channels, `uvicorn[standard]`, Celery, `psycopg[binary]`, `redis`, `pytest`, `PyYAML`) e `pyproject.toml` (`[tool.pytest.ini_options]` com `addopts = "--ds=config.settings.test"` e `[tool.ruff]`).
   - Configurado split de settings (`config/settings/base.py`, `development.py`, `production.py`, `test.py`), `config/asgi.py`, `config/celery.py` e `config/urls.py`.
   - Registrados os 7 apps locais na ordem do DAG (`core`, `accounts`, `contacts`, `whatsapp`, `conversations`, `realtime`, `reports`).
   - Implementado `AUTH_USER_MODEL = "accounts.User"` mínimo (`User(AbstractUser)`, `db_table = "accounts_user"`) e gerada a migração inicial `apps/accounts/migrations/0001_initial.py`.
   - Implementada fundação POO em `apps/core/` (`TimeStampedModel`, `DomainError`, `ValidationDomainError`, `PermissionDeniedError`, `BaseService` e `HealthCheckView` em `GET /api/health/`).

3. **Frontend Vue 3 (`frontend/`):**
   - Configurado `Dockerfile` (`node:20-alpine`), `package.json`, `vite.config.js` (proxy `/api` e `/ws`, configuração `Vitest` com `jsdom`), `tailwind.config.js` (`darkMode: "class"`), `postcss.config.js` e `index.html` (`lang="pt-BR"`).
   - Implementado `vue-i18n` (`pt-BR`), tokens CSS semânticos claro/escuro (`src/assets/styles/main.css`), `ui.store.js` (`STORAGE_KEY = "whatsapp_inbox_theme"`), `ApiClient.js` (`ApiError`, interceptors JWT, refresh *single-flight*, `postMultipart`), `router/` e `App.vue`.

4. **Suítes de Testes Automatizados (Execução Paralela `AGENTS.md` §3.2.4):**
   - `backend/tests/etapa1/` (`17` testes `pytest`).
   - `frontend/src/tests/` (`10` testes `Vitest`).

---

## 2. Arquivos Criados e Alterados

### Raiz e Documentação
- [`docker-compose.yml`](../../../../docker-compose.yml) (criado)
- [`.env.example`](../../../../.env.example) (criado)
- [`docs/versions/v1/etapa1/DECISIONS.md`](DECISIONS.md) (atualizado para `APROVADO` após Gate)
- [`docs/versions/v1/etapa1/REPORT.md`](REPORT.md) (criado)
- Mapas criados/atualizados: [`MAP.md`](../../../../MAP.md), [`docs/versions/v1/MAP.md`](../MAP.md), [`backend/MAP.md`](../../../../backend/MAP.md), [`backend/apps/MAP.md`](../../../../backend/apps/MAP.md), [`backend/config/MAP.md`](../../../../backend/config/MAP.md), [`backend/tests/MAP.md`](../../../../backend/tests/MAP.md), [`frontend/MAP.md`](../../../../frontend/MAP.md), [`frontend/src/MAP.md`](../../../../frontend/src/MAP.md).

### `backend/` (Produção — `be-coder`)
- `backend/Dockerfile`, `backend/requirements.txt`, `backend/pyproject.toml`, `backend/manage.py`
- `backend/config/__init__.py`, `asgi.py`, `celery.py`, `urls.py`
- `backend/config/settings/__init__.py`, `base.py`, `development.py`, `production.py`, `test.py`
- `backend/apps/__init__.py`
- `backend/apps/core/__init__.py`, `apps.py`, `models.py`, `exceptions.py`, `services.py`, `views.py`
- `backend/apps/accounts/__init__.py`, `apps.py`, `models.py`, `migrations/__init__.py`, `migrations/0001_initial.py`
- `backend/apps/contacts/{__init__.py, apps.py}`
- `backend/apps/conversations/{__init__.py, apps.py}`
- `backend/apps/whatsapp/{__init__.py, apps.py}`
- `backend/apps/realtime/{__init__.py, apps.py}`
- `backend/apps/reports/{__init__.py, apps.py}`

### `frontend/` (Produção — `fe-coder`)
- `frontend/Dockerfile`, `frontend/package.json`, `frontend/vite.config.js`, `frontend/tailwind.config.js`, `frontend/postcss.config.js`, `frontend/index.html`
- `frontend/src/main.js`, `frontend/src/App.vue`, `frontend/src/assets/styles/main.css`, `frontend/src/config/env.js`
- `frontend/src/i18n/index.js`, `frontend/src/i18n/locales/pt-BR.json`
- `frontend/src/router/index.js`, `frontend/src/router/routes.js`
- `frontend/src/services/http/ApiClient.js`
- `frontend/src/stores/ui.store.js`

### Testes (`tester-2`)
- `backend/tests/etapa1/__init__.py`, `conftest.py`, `test_settings_and_connections.py`, `test_healthcheck.py`, `test_core_poo.py`, `test_accounts_and_apps.py`, `test_infra_hygiene.py`
- `frontend/src/tests/setup.js`, `i18n.spec.js`, `ui.store.spec.js`, `apiClient.spec.js`

---

## 3. Decisões Efetivadas e Ajustes Aplicados

- **Porta do Backend:** `BACKEND_PORT=8073` (`"${BACKEND_PORT:-8073}:8000"`) e `FRONTEND_PORT=5173`.
- **Mounts `:ro` no container `backend`:** `./docker-compose.yml:/repo/docker-compose.yml:ro`, `./.env.example:/repo/.env.example:ro` e `./.gitignore:/repo/.gitignore:ro` para viabilizar `test_infra_hygiene.py` dentro do container sem expor `.env`.
- **Forçamento de settings no `pytest`:** adicionado `addopts = "--ds=config.settings.test"` em `backend/pyproject.toml` porque o container `backend` define `DJANGO_SETTINGS_MODULE=config.settings.development` via `.env`.
- **Ajuste em `apiClient.spec.js`:** alinhado ao retorno direto (`response.data` unwrapped) de `ApiClient.get()` e `ApiClient.postMultipart()`.
- **Limpeza de Docker Build Cache:** executada limpeza prévia de `4.694 GB` antes do build das imagens da Etapa 1.

---

## 4. Resultados Reais das Validações e Testes

| Validação / Comando | Resultado Observado |
|---|---|
| `docker compose ps` | `6/6` containers `healthy` (`whatsapp-inbox-db-1`, `whatsapp-inbox-redis-1`, `whatsapp-inbox-backend-1`, `whatsapp-inbox-celery_worker-1`, `whatsapp-inbox-celery_beat-1`, `whatsapp-inbox-frontend-1`) |
| `GET http://127.0.0.1:8073/api/health/` | `HTTP 200` — `{"status":"ok","services":{"database":"ok","redis":"ok"}}` |
| `GET http://127.0.0.1:5173/` | `HTTP 200` |
| `docker compose exec -T backend python manage.py check` | `System check identified no issues (0 silenced).` |
| `docker compose exec -T backend python manage.py makemigrations --check --dry-run` | `No changes detected` |
| `docker compose exec -T backend pytest -v` | `17 passed in 1.77s` |
| `docker compose exec -T frontend npm test -- --run` | `Test Files 3 passed (3)` / `Tests 10 passed (10)` em `2.20s` (`apiClient.spec.js`: 4, `ui.store.spec.js`: 4, `i18n.spec.js`: 2) |
| `docker compose exec -T frontend npm run build` | `✓ 36 modules transformed`, `✓ built in 3.26s` (exit code `0`) |
| `python3 -m unittest discover -s tests/etapa0 -v` | `9/10 ok`; 1 falha pré-existente em `test_gitignore_rules_and_check_ignore` porque `teste_ptt.b64` não está mais presente na raiz do repositório (removido fora da Etapa 1) |
| `df -h /home/luan/whatsapp-inbox` (pós-build) | `38G` total, `27G` usado, `8.9G` livres (`76%`) |

---

## 5. Pendências para Próximas Etapas (Etapa 2)

- Autenticação JWT (`/api/v1/auth/*` — login, refresh, logout), `Team` / `TeamMembership`, `AgentViewSet`, `ProfileView`, recuperação de senha via SMTP Zimbra e documentação OpenAPI (`drf-spectacular`).

---

## 6. Confirmação de Mapas

- [`MAP.md`](../../../../MAP.md) e [`docs/versions/v1/MAP.md`](../MAP.md) atualizados, e criados os mapas secundários [`backend/MAP.md`](../../../../backend/MAP.md), [`backend/apps/MAP.md`](../../../../backend/apps/MAP.md), [`backend/config/MAP.md`](../../../../backend/config/MAP.md), [`backend/tests/MAP.md`](../../../../backend/tests/MAP.md), [`frontend/MAP.md`](../../../../frontend/MAP.md) e [`frontend/src/MAP.md`](../../../../frontend/src/MAP.md).
