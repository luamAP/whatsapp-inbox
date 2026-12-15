# DECISIONS — v1 / Etapa 1: Infraestrutura Docker, Projeto Base e Pipeline de Testes

**Versão:** `v1`  
**Etapa:** `etapa1`  
**Status:** `APROVADO` (Gate [`AGENTS.md`](../../../../AGENTS.md) §3.2.3 concluído)  
**Baseado em:** [`SPEC.md`](SPEC.md)

---

## 1. Síntese das Fontes, Continuidade da Etapa 0 e Neutralização de *Drifts*

Seguindo a hierarquia de fonte de verdade definida em [`AGENTS.md`](../../../../AGENTS.md) §2.3:

1. **Nível 1 (em construção / sujeito à aprovação no Gate):** este `DECISIONS.md`.
2. **Nível 2 (fonte consolidada do MVP):** [`docs/02-proposta-etapas.md`](../../../02-proposta-etapas.md) e [`docs/03-duvidas-em-aberto.md`](../../../03-duvidas-em-aberto.md).
3. **Nível 3 (referência técnica inicial):** [`docs/01-analise-chatwoot.md`](../../../01-analise-chatwoot.md), [`docs/analise/backend.md`](../../../analise/backend.md) e [`docs/analise/frontend.md`](../../../analise/frontend.md).

### 1.1 Continuidade da Etapa 0 (Decisões Aprovadas e Evidências da VM)

Da [`etapa0/DECISIONS.md`](../etapa0/DECISIONS.md) e [`etapa0/REPORT.md`](../etapa0/REPORT.md), são herdadas como premissas congeladas para a Etapa 1:

- **Decisões arquiteturais aplicadas diretamente na Etapa 1:**
  - **`D-03`:** `AUTH_USER_MODEL = "accounts.User"` congelado antes da primeira migração do projeto (`apps/accounts/migrations/0001_initial.py`).
  - **`D-04`:** Servidor ASGI único **`uvicorn[standard]`** (`uvicorn config.asgi:application`) e healthcheck por processo/PID no container `celery_beat` (pois ainda não existem tasks periódicas até a Etapa 10).
  - **`D-05`:** Antecipação de `vue-i18n` (`pt-BR`), modo escuro obrigatório (`darkMode: 'class'` + tokens semânticos CSS + `ui.store.js`) e `Vitest` já no scaffold `frontend/` da Etapa 1.
  - **Contexto de continuidade (`D-01`, `D-02`, `D-06`, `D-07`, `D-08`):** DAG de apps sem ciclos (`core` ← `accounts` ← `whatsapp`/`contacts` ← `conversations` ← `reports`), preservado desde o registro inicial dos 7 apps.
- **Evidências reais coletadas na VM (`scripts/preflight_vm.sh`):**
  - **Rede Docker da Evolution API:** **`evolutionapi_default`** (gateway `172.19.0.1`, IP do container `evolution_api` `172.19.0.3`, aliases `evolution_api`, `evolution-api`).
  - **Portas TCP já ocupadas na VM:** `80`, `5432`, `6379`, `8080`, `3005`, `5434`. Portas livres observadas: `8000`, `8001`, `5173`, `8081`.
  - **SMTP Zimbra validado:** `mailsmtp.manaus.am.gov.br:587` (`STARTTLS`, certificado válido `*.manaus.am.gov.br`, `Verify return code: 0`).
  - **Disco disponível na VM:** `6.8G` livres (`81%` de uso em `/`), com `4.694GB` recuperáveis em Docker Build Cache (`docker system df`) — exige imagens `-slim`/`-alpine` e rotação de logs obrigatória.

### 1.2 Neutralização de *Drifts* (`docs/analise/*` vs Fontes Consolidadas)

| Tema | *Drift* nos Docs Iniciais | Posição Consolidada Adotada na Etapa 1 |
|---|---|---|
| **Nome da rede Docker Evolution** | `03-duvidas-em-aberto.md` L13 citava `evolution_default` na resposta textual após citar `evolutionapi_default` | Adotar **`evolutionapi_default`** (`external: true`), nome real confirmado na VM em [`etapa0/REPORT.md`](../etapa0/REPORT.md) §3 `[1/7]`. |
| **Multi-instância vs Inbox única** | `docs/analise/backend.md` (§4.1/4.2) previa `Inbox` + `InboxMember` e `docs/analise/frontend.md` (§2.1/2.2) assumia instância única fixa | Manter os 7 apps limpos (`core`, `accounts`, `contacts`, `conversations`, `whatsapp`, `realtime`, `reports`); sem model `Inbox` separado (`D-02`). |
| **`vue-i18n`, Dark Mode e `Vitest` no Frontend** | `docs/analise/frontend.md` (§3.1/3.2) não listava `i18n/`, `Vitest` nem obrigatoriedade do modo escuro na base | Incluir `src/i18n/` (`pt-BR`), `darkMode: 'class'` + `ui.store.js` e `Vitest` desde a Etapa 1 (`D-05`). |
| **Contrato `/api/health/` no HTTP 503** | `SPEC.md` §5.1 grafou `"status": "error"` no exemplo 503 | Padronizar **`"status": "degraded"`** no HTTP `503` (mantendo `"database": "ok" \| "error"` e `"redis": "ok" \| "error"` em `services`), sendo este `DECISIONS.md` a fonte única de verdade pós-aprovação. |

---

## 2. Arquitetura e Árvore Exata de Arquivos a Criar na Etapa 1

```text
/home/luan/whatsapp-inbox/
├── docker-compose.yml
├── .env.example
├── backend/
│   ├── MAP.md                                  # Criado na execução pós-aprovação
│   ├── Dockerfile
│   ├── pyproject.toml                          # Config pytest + ruff (sem duplicar deps)
│   ├── requirements.txt                        # Fonte única de dependências Python
│   ├── manage.py
│   ├── config/
│   │   ├── __init__.py
│   │   ├── asgi.py
│   │   ├── celery.py
│   │   ├── urls.py
│   │   └── settings/
│   │       ├── __init__.py
│   │       ├── base.py
│   │       ├── development.py
│   │       ├── production.py
│   │       └── test.py
│   ├── apps/
│   │   ├── MAP.md                              # Criado na execução pós-aprovação
│   │   ├── __init__.py
│   │   ├── core/
│   │   │   ├── __init__.py
│   │   │   ├── apps.py
│   │   │   ├── exceptions.py
│   │   │   ├── models.py
│   │   │   ├── services.py
│   │   │   └── views.py
│   │   ├── accounts/
│   │   │   ├── __init__.py
│   │   │   ├── apps.py
│   │   │   ├── models.py
│   │   │   └── migrations/
│   │   │       ├── __init__.py
│   │   │       └── 0001_initial.py
│   │   ├── contacts/
│   │   │   ├── __init__.py
│   │   │   └── apps.py
│   │   ├── conversations/
│   │   │   ├── __init__.py
│   │   │   └── apps.py
│   │   ├── whatsapp/
│   │   │   ├── __init__.py
│   │   │   └── apps.py
│   │   ├── realtime/
│   │   │   ├── __init__.py
│   │   │   └── apps.py
│   │   └── reports/
│   │       ├── __init__.py
│   │       └── apps.py
│   └── tests/                                  # Posse exclusiva do tester
│       └── etapa1/
│           ├── __init__.py
│           ├── conftest.py
│           ├── test_settings_and_connections.py
│           ├── test_healthcheck.py
│           ├── test_core_poo.py
│           ├── test_accounts_and_apps.py
│           └── test_infra_hygiene.py
└── frontend/
    ├── MAP.md                                  # Criado na execução pós-aprovação
    ├── Dockerfile
    ├── package.json
    ├── vite.config.js
    ├── tailwind.config.js
    ├── postcss.config.js
    ├── index.html
    └── src/
        ├── MAP.md                              # Criado na execução pós-aprovação
        ├── main.js
        ├── App.vue
        ├── assets/
        │   └── styles/
        │       └── main.css
        ├── config/
        │   └── env.js
        ├── i18n/
        │   ├── index.js
        │   └── locales/
        │       └── pt-BR.json
        ├── router/
        │   ├── index.js
        │   └── routes.js
        ├── services/
        │   └── http/
        │       └── ApiClient.js
        ├── stores/
        │   └── ui.store.js
        └── tests/                              # Posse exclusiva do tester
            ├── setup.js
            ├── i18n.spec.js
            ├── ui.store.spec.js
            └── apiClient.spec.js
```

---

## 3. Especificação Técnica Detalhada por Camada

### 3.1 Orquestração Docker (`docker-compose.yml`) e `.env.example`

#### `docker-compose.yml` (6 Serviços)

Todos os 6 serviços compartilham:
- `restart: unless-stopped`
- `logging`:
  ```yaml
  logging:
    driver: json-file
    options:
      max-size: "10m"
      max-file: "3"
  ```
- Volumes nomeados: `postgres_data`, `redis_data`, `media_data`.
- Redes:
  - `inbox_internal`: `driver: bridge`
  - `evolutionapi_default`: `external: true`

| Serviço | Imagem / Build | `command` | Volumes | Redes | Portas Host (via `.env`) | `healthcheck` Exato |
|---|---|---|---|---|---|---|
| **`db`** | `postgres:16-alpine` | Padrão da imagem | `postgres_data:/var/lib/postgresql/data` | `inbox_internal` | **Nenhuma** (sem bind em `5432`) | `["CMD-SHELL", "pg_isready -U ${POSTGRES_USER:-whatsapp_inbox} -d ${POSTGRES_DB:-whatsapp_inbox}"]` |
| **`redis`** | `redis:7-alpine` | `redis-server --appendonly yes` | `redis_data:/data` | `inbox_internal` | **Nenhuma** (sem bind em `6379`) | `["CMD", "redis-cli", "ping"]` |
| **`backend`** | `build: ./backend` | `sh -c "python manage.py migrate --noinput && uvicorn config.asgi:application --host 0.0.0.0 --port 8000 --reload"` *(ou `--workers ${UVICORN_WORKERS:-2}` em produção)* | `./backend:/app`, `media_data:/app/media`, `./docker-compose.yml:/repo/docker-compose.yml:ro`, `./.env.example:/repo/.env.example:ro`, `./.gitignore:/repo/.gitignore:ro` *(mount `:ro` apenas desses 3 arquivos de raiz para `test_infra_hygiene.py`; nunca montar `.env`)* | `inbox_internal`, `evolutionapi_default` | `"${BACKEND_PORT:-8073}:8000"` | `["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health/', timeout=3)"]` |
| **`celery_worker`** | `build: ./backend` | `celery -A config worker -l info --concurrency=${CELERY_CONCURRENCY:-4}` | `./backend:/app`, `media_data:/app/media` | `inbox_internal`, `evolutionapi_default` | Nenhuma | `["CMD-SHELL", "celery -A config inspect ping -d celery@$$HOSTNAME"]` |
| **`celery_beat`** | `build: ./backend` | `celery -A config beat -l info --pidfile=/tmp/celerybeat.pid` | `./backend:/app` | `inbox_internal` | Nenhuma | `["CMD-SHELL", "test -f /tmp/celerybeat.pid && kill -0 $$(cat /tmp/celerybeat.pid)"]` |
| **`frontend`** | `build: ./frontend` | `npm run dev -- --host 0.0.0.0 --port 5173` | `./frontend:/app`, `/app/node_modules` | `inbox_internal` | `"${FRONTEND_PORT:-5173}:5173"` | `["CMD-SHELL", "wget -qO- http://127.0.0.1:5173/ >/dev/null 2>&1 || exit 1"]` |

> **Observações operacionais do Compose:**
> - `backend`, `celery_worker` e `celery_beat` declaram `depends_on` com `condition: service_healthy` para `db` e `redis`.
> - `celery_worker` e `celery_beat` também dependem de `backend` (`service_healthy`) para garantir que `manage.py migrate` já foi aplicado antes dos workers iniciarem.
> - `frontend` declara `depends_on` com `backend` (`service_healthy`).
> - `env_file: [.env]` nos serviços `db`, `backend`, `celery_worker`, `celery_beat` (com variáveis de banco também passadas via `environment` para `db`).

#### `.env.example` (Variáveis Obrigatórias, Zero Segredos Reais)

- **Compose / Portas:** `BACKEND_PORT=8073`, `FRONTEND_PORT=5173`, `UVICORN_WORKERS=2`, `CELERY_CONCURRENCY=4`
- **Django / Segurança:** `DJANGO_SETTINGS_MODULE=config.settings.development`, `SECRET_KEY=change-me-in-local-env`, `DEBUG=true`, `ALLOWED_HOSTS=localhost,127.0.0.1,backend,172.22.3.126`, `CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173,http://172.22.3.126:5173`, `CSRF_TRUSTED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173,http://172.22.3.126:5173`
- **PostgreSQL:** `POSTGRES_DB=whatsapp_inbox`, `POSTGRES_USER=whatsapp_inbox`, `POSTGRES_PASSWORD=change-me-db-password`, `POSTGRES_HOST=db`, `POSTGRES_PORT=5432`, `CONN_MAX_AGE=60`, `DATABASE_URL=postgresql://whatsapp_inbox:change-me-db-password@db:5432/whatsapp_inbox`
- **Redis / Celery:** `REDIS_URL=redis://redis:6379/0`, `CELERY_BROKER_URL=redis://redis:6379/1`, `CELERY_RESULT_BACKEND=redis://redis:6379/2`
- **Evolution API v2.3.7:** `EVOLUTION_BASE_URL=http://evolution_api:8080` *(comentário: alternativa via host/Nginx `http://172.22.3.126:8080`)*, `EVOLUTION_API_KEY=change-me-evolution-global-key`, `EVOLUTION_INSTANCE_NAME=suporte_glpi`
- **Mídia e Feature Flags:** `MEDIA_ROOT=/app/media`, `MAX_UPLOAD_SIZE_MB=180`, `MEDIA_RETENTION_DAYS=100`, `ENABLE_WHATSAPP_BUTTONS=false`
- **SMTP Zimbra (Etapas 2 e 13):** `EMAIL_HOST=mailsmtp.manaus.am.gov.br`, `EMAIL_PORT=587`, `EMAIL_USE_TLS=true`, `EMAIL_HOST_USER=noreply@manaus.am.gov.br`, `EMAIL_HOST_PASSWORD=`, `DEFAULT_FROM_EMAIL=noreply@manaus.am.gov.br`
- **Frontend (`Vite`):** `VITE_API_BASE_URL=/api`, `VITE_WS_BASE_URL=/ws`, `VITE_PROXY_TARGET=http://backend:8000`

---

### 3.2 Backend (`backend/`)

#### Dependências (`requirements.txt` + `pyproject.toml`)
- **Escolha única e limpa:** todas as dependências Python ficam exclusivamente em `backend/requirements.txt` (instaladas no `Dockerfile` via `pip install --no-cache-dir -r requirements.txt`). `backend/pyproject.toml` contém **apenas** configuração de ferramentas (`[tool.pytest.ini_options]`, `[tool.ruff]`), sem lista paralela de dependências.
- Pacotes em `requirements.txt`:
  - Core Django/ASGI/DRF: `Django>=5.1,<5.2`, `djangorestframework>=3.15,<4.0`, `django-cors-headers>=4.4`, `uvicorn[standard]>=0.30`, `channels>=4.1`, `channels-redis>=4.2`
  - Banco/Redis/Celery: `psycopg[binary]>=3.2`, `dj-database-url>=2.2`, `redis>=5.0`, `celery>=5.4`
  - Testes / Infra: `pytest>=8.3`, `pytest-django>=4.9`, `pytest-asyncio>=0.24`, `factory-boy>=3.3`, `PyYAML>=6.0`

#### Split de Settings (`config/settings/`)
- **`base.py`:**
  - `INSTALLED_APPS`: apps padrão Django (`admin`, `auth`, `contenttypes`, `sessions`, `messages`, `staticfiles`), `rest_framework`, `corsheaders`, `channels`, e os **7 apps locais** na ordem do DAG:
    1. `apps.core`
    2. `apps.accounts`
    3. `apps.contacts`
    4. `apps.whatsapp`
    5. `apps.conversations`
    6. `apps.realtime`
    7. `apps.reports`
  - `AUTH_USER_MODEL = "accounts.User"` (`D-03`).
  - `ASGI_APPLICATION = "config.asgi.application"`.
  - `DATABASES`: configurado via `dj_database_url` a partir de `DATABASE_URL` (com fallback pelas variáveis `POSTGRES_*` e `CONN_MAX_AGE`).
  - `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`, `CHANNEL_LAYERS` (`channels_redis.core.RedisChannelLayer` apontando para `REDIS_URL`).
  - `MEDIA_ROOT`, `MEDIA_URL = "/media/"`, `MAX_UPLOAD_SIZE_MB`, `MEDIA_RETENTION_DAYS`, `ENABLE_WHATSAPP_BUTTONS`.
  - `EVOLUTION_BASE_URL`, `EVOLUTION_API_KEY`, `EVOLUTION_INSTANCE_NAME`.
  - `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`.
  - `LANGUAGE_CODE = "pt-br"`, `TIME_ZONE = "America/Manaus"` *(ou `UTC` com exibição local; `USE_TZ = True`)*.
- **`development.py`:** importa `*` de `base`, `DEBUG = True`, `ALLOWED_HOSTS` permissivo via env (`["localhost", "127.0.0.1", "backend"]`).
- **`production.py`:** importa `*` de `base`, `DEBUG = False`, validação obrigatória de `SECRET_KEY` não vazia/não padrão e `ALLOWED_HOSTS` explícito, headers de proxy reverso (`SECURE_PROXY_SSL_HEADER`).
- **`test.py`:** importa `*` de `base`, `DEBUG = False`, `PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]`, `CELERY_TASK_ALWAYS_EAGER = True`, `EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"`.

#### Contratos e Assinaturas Exatas (`apps/core/` e `apps/accounts/`)

1. **`apps/core/models.py`:**
   ```python
   class TimeStampedModel(models.Model):
       created_at = models.DateTimeField(auto_now_add=True, db_index=True)
       updated_at = models.DateTimeField(auto_now=True)

       class Meta:
           abstract = True
   ```

2. **`apps/core/exceptions.py`:**
   ```python
   class DomainError(Exception):
       def __init__(self, code: str, message: str, details: dict | None = None):
           self.code = code
           self.message = message
           self.details = details or {}
           super().__init__(message)

   class ValidationDomainError(DomainError):
       pass

   class PermissionDeniedError(DomainError):
       pass
   ```

3. **`apps/core/services.py`:**
   ```python
   class BaseService(ABC):
       def __init__(self) -> None:
           self._post_commit_callbacks: list[Callable[[], Any]] = []

       def register_post_commit(self, callback: Callable[[], Any]) -> None:
           self._post_commit_callbacks.append(callback)

       def execute(self, *args: Any, **kwargs: Any) -> Any:
           self._post_commit_callbacks = []
           with transaction.atomic():
               result = self._run(*args, **kwargs)
               for callback in self._post_commit_callbacks:
                   transaction.on_commit(callback)
               return result

       @abstractmethod
       def _run(self, *args: Any, **kwargs: Any) -> Any:
           raise NotImplementedError
   ```

4. **`apps/core/views.py` (`GET /api/health/`):**
   - Classe `HealthCheckView(APIView)` com `permission_classes = [AllowAny]` e `authentication_classes = []`.
   - Verifica PostgreSQL (`connections["default"].cursor()` + `SELECT 1`) e Redis (`redis.from_url(settings.REDIS_URL, socket_connect_timeout=2, socket_timeout=2).ping()`).
   - Se ambos responderem sem erro → HTTP `200`:
     ```json
     {"status": "ok", "services": {"database": "ok", "redis": "ok"}}
     ```
   - Se DB ou Redis falharem → HTTP `503`:
     ```json
     {"status": "degraded", "services": {"database": "ok | error", "redis": "ok | error"}}
     ```

5. **`apps/accounts/models.py` e `apps/accounts/migrations/0001_initial.py`:**
   ```python
   class User(AbstractUser):
       class Meta:
           db_table = "accounts_user"
   ```
   - Migração inicial `0001_initial.py` gerada via `makemigrations accounts` antes de qualquer outra migração de domínio (`D-03`).

---

### 3.3 Frontend (`frontend/`)

#### `vite.config.js` e `tailwind.config.js`
- **`vite.config.js`:**
  - Plugins: `@vitejs/plugin-vue`.
  - `server`: `host: "0.0.0.0"`, `port: 5173`, `watch: { usePolling: true }`, `proxy`:
    - `"/api"`: `{ target: process.env.VITE_PROXY_TARGET || "http://backend:8000", changeOrigin: true }`
    - `"/ws"`: `{ target: process.env.VITE_PROXY_TARGET || "http://backend:8000", ws: true, changeOrigin: true }`
  - `test`: `{ environment: "jsdom", globals: true, setupFiles: ["./src/tests/setup.js"] }`.
- **`tailwind.config.js`:**
  - `darkMode: "class"` (`D-05`), `content: ["./index.html", "./src/**/*.{vue,js}"]`.
- **`src/assets/styles/main.css`:**
  - Diretivas `@tailwind base; @tailwind components; @tailwind utilities;` e variáveis CSS semânticas em `:root` (tema claro) e `.dark` (tema escuro).

#### `src/i18n/index.js` e `src/i18n/locales/pt-BR.json`
- Instância `createI18n({ legacy: false, locale: "pt-BR", fallbackLocale: "pt-BR", messages: { "pt-BR": ptBR } })`.
- `pt-BR.json` com chaves estruturadas iniciais (`app.name`, `common.loading`, `health.ok`, `theme.dark`, `theme.light`, `errors.network`, `errors.unauthorized`).

#### `src/stores/ui.store.js` (Pinia)
- Chave de persistência: `STORAGE_KEY = "whatsapp_inbox_theme"`.
- Estado: `theme` (`ref("light")`, inicializado de `localStorage` ou `prefers-color-scheme` se ausente).
- Getter: `isDark = computed(() => theme.value === "dark")`.
- Ações:
  - `applyTheme(nextTheme)`: valida `"dark" | "light"`, atualiza `theme.value`, aplica/remove classe `"dark"` em `document.documentElement.classList`, salva em `localStorage.setItem(STORAGE_KEY, nextTheme)`.
  - `setTheme(nextTheme)`: delega para `applyTheme`.
  - `toggleTheme()`: alterna entre `"dark"` e `"light"` via `applyTheme`.
  - `initTheme()`: lê `localStorage.getItem(STORAGE_KEY)` (fallback `"light"`) e chama `applyTheme`.

#### `src/services/http/ApiClient.js`
- Classe `ApiError extends Error`:
  - `constructor({ status, code, message, details = null })`
- Classe `ApiClient`:
  - `constructor({ baseURL = env.apiBaseUrl, getAccessToken, getRefreshToken, onTokensUpdated, onAuthFailure } = {})`
  - Instância `axios.create({ baseURL, headers: { "Content-Type": "application/json" } })`.
  - **Request interceptor:** injeta `Authorization: Bearer ${token}` quando `getAccessToken()` retornar token válido.
  - **Response interceptor (401 + refresh *single-flight*):**
    - Mantém `this._refreshPromise = null`.
    - Ao receber `401` (e `!originalRequest._retry` e `!isRefreshEndpoint`):
      - Marca `originalRequest._retry = true`.
      - Se `this._refreshPromise` já estiver ativa, aguarda a mesma promessa (*single-flight*, evitando múltiplos `/auth/refresh/` paralelos).
      - Caso contrário, inicia `this._refreshPromise = this._performRefresh()` (com `finally(() => { this._refreshPromise = null })`).
      - Se o refresh tiver sucesso: atualiza via `onTokensUpdated`, reenvia `originalRequest` com o novo `Bearer`.
      - Se o refresh falhar ou não houver `refreshToken`: aciona `onAuthFailure(error)` e rejeita com `ApiError`.
    - Converte erros Axios em `ApiError({ status, code, message, details })`.
  - **Métodos públicos:**
    - `get(path, params = {}, config = {})`
    - `post(path, data = {}, config = {})`
    - `patch(path, data = {}, config = {})`
    - `delete(path, config = {})`
    - `postMultipart(path, formData, onUploadProgress = null, config = {})` (envia `FormData` com `headers: { "Content-Type": "multipart/form-data" }` e callback `onUploadProgress`).

---

### 3.4 Mapas a Criar/Atualizar na Execução Pós-Aprovação (`AGENTS.md` §1.3 e §1.5)

Antes de gerar `etapa1/REPORT.md`, o agente de codificação deve criar/atualizar:
1. `backend/MAP.md` (cobrindo `Dockerfile`, `pyproject.toml`, `requirements.txt`, `manage.py`, `config/`, `apps/` e `tests/`).
2. `backend/apps/MAP.md` (cobrindo os 7 apps Django).
3. `frontend/MAP.md` (cobrindo `Dockerfile`, `package.json`, `vite.config.js`, `tailwind.config.js`, `postcss.config.js`, `index.html`, `src/`).
4. `frontend/src/MAP.md` (cobrindo `main.js`, `App.vue`, `assets/`, `config/`, `i18n/`, `router/`, `services/`, `stores/`, `tests/`).
5. `MAP.md` (raiz): mover `backend/`, `frontend/`, `docker-compose.yml` e `.env.example` de "Estrutura Planejada" para "Estrutura Atual" e registrar `backend/MAP.md` e `frontend/MAP.md` no índice.
6. `docs/versions/v1/MAP.md`: atualizar status da `etapa1/` para `Aprovado` / `Concluído` ao encerrar a etapa.

---

## 4. Plano de Testes Obrigatórios (Workers Paralelos Pós-Aprovação)

### 4.1 Backend (`backend/tests/etapa1/` via `docker compose exec -T backend pytest`)

1. **`test_settings_and_connections.py`:**
   - Valida carregamento de `config.settings.test` e presença das configurações críticas (`AUTH_USER_MODEL`, `MEDIA_ROOT`, `EVOLUTION_BASE_URL`, `ENABLE_WHATSAPP_BUTTONS`).
   - Executa `SELECT 1` real no PostgreSQL de teste e `PING` real no Redis de teste.
2. **`test_healthcheck.py`:**
   - `GET /api/health/` com dependências reais operacionais → HTTP `200` e `{"status": "ok", "services": {"database": "ok", "redis": "ok"}}`.
   - `GET /api/health/` simulando falha do PostgreSQL → HTTP `503` e `{"status": "degraded", "services": {"database": "error", "redis": "ok"}}`.
   - `GET /api/health/` simulando falha do Redis → HTTP `503` e `{"status": "degraded", "services": {"database": "ok", "redis": "error"}}`.
3. **`test_core_poo.py`:**
   - `BaseService`: execução bem-sucedida realiza commit no banco e dispara callbacks `register_post_commit` somente após o commit.
   - `BaseService`: exceção dentro de `_run()` realiza rollback completo no banco e **não** dispara callbacks `register_post_commit`.
   - `TimeStampedModel`: verifica `abstract = True` e campos `created_at` / `updated_at`.
   - `DomainError`, `ValidationDomainError`, `PermissionDeniedError`: valida herança e atributos `code`, `message`, `details`.
4. **`test_accounts_and_apps.py`:**
   - Valida `settings.AUTH_USER_MODEL == "accounts.User"` e `get_user_model() is User`.
   - Valida os 7 apps instalados em `INSTALLED_APPS` (`apps.core`, `apps.accounts`, `apps.contacts`, `apps.whatsapp`, `apps.conversations`, `apps.realtime`, `apps.reports`).
   - Valida `python manage.py check` e `python manage.py makemigrations --check --dry-run` sem pendências.
5. **`test_infra_hygiene.py`:**
   - Valida que `.env.example` contém todas as chaves esperadas sem segredos reais e que `.env` está listado no `.gitignore`.
   - Valida integridade estrutural de `docker-compose.yml` (6 serviços, `restart: unless-stopped`, `healthcheck`, `logging`, rede externa `evolutionapi_default` e ausência de bind `5432`/`6379`).

### 4.2 Frontend (`frontend/src/tests/` via `docker compose exec -T frontend npm test -- --run`)

1. **`i18n.spec.js`:** verifica locale padrão `pt-BR` e carregamento das mensagens base.
2. **`ui.store.spec.js`:** verifica alternância `dark`/`light`, persistência em `localStorage` e aplicação/remoção da classe `dark` em `document.documentElement`.
3. **`apiClient.spec.js`:** verifica injeção de `Authorization: Bearer ...`, fluxo de refresh *single-flight* em múltiplos `401` concorrentes (apenas 1 chamada de refresh disparada) e tratamento/disparo de `onAuthFailure` + `ApiError` quando o refresh falha.
4. **Build de produção:** `docker compose exec -T frontend npm run build` conclui com exit code `0`.

### 4.3 Infraestrutura (Validação End-to-End)

- `docker compose config` sem erros.
- `docker compose up -d --build` sobe os 6 containers (`db`, `redis`, `backend`, `celery_worker`, `celery_beat`, `frontend`) e todos reportam `healthy` (`6/6`).

---

## 5. Divisão Estrita de Propriedade de Arquivos (Execução em Paralelo Pós-Aprovação)

Seguindo [`AGENTS.md`](../../../../AGENTS.md) §3.2.4 (**zero colisão entre codificação e testes**):

| Papel | Arquivos Exclusivos | Proibições |
|---|---|---|
| **`be-coder`** | `docker-compose.yml`, `.env.example`, `backend/` (produção, `Dockerfile`, `pyproject.toml`, `requirements.txt`, `manage.py`, `config/`, `apps/`, migração inicial — **exceto** `backend/tests/*`), atualização final de `MAP.md` / submapas e `docs/versions/v1/etapa1/REPORT.md` (pós-testes verdes) | Não edita `backend/tests/*`, `frontend/*` nem `referencias/*` |
| **`fe-coder`** | `frontend/` (produção, `Dockerfile`, `package.json`, `vite.config.js`, `tailwind.config.js`, `postcss.config.js`, `index.html`, `src/` — **exceto** `frontend/src/tests/*`) | Não edita `frontend/src/tests/*`, `backend/*`, `docker-compose.yml` nem `referencias/*` |
| **`tester` (paralelo)** | **EXCLUSIVAMENTE** `backend/tests/etapa1/*` e `frontend/src/tests/*` | **Nunca** edita código de produção (`backend/apps/*`, `backend/config/*`, `frontend/src/stores/*`, `frontend/src/services/*`, `docker-compose.yml`, `.env.example`, docs) |

---

## 6. Checklist de Aprovação Humana (Gate [`AGENTS.md`](../../../../AGENTS.md) §3.2.3)

Para liberar a codificação paralela da **v1 / Etapa 1**, o usuário precisa aprovar `SPEC.md` + `DECISIONS.md` e confirmar as 5 lacunas abertas de [`SPEC.md`](SPEC.md) §7:

| # | Lacuna (`SPEC.md` §7) | Opção Recomendada para Confirmação | Decisão do Usuário |
|---|---|---|---|
| **1** | **Portas publicadas no host da VM** | `backend`: `8073:8000` (`BACKEND_PORT=8073`), `frontend`: `5173:5173` (`FRONTEND_PORT=5173`), `db` e `redis` dedicados sem bind em `5432`/`6379` (apenas rede interna `inbox_internal`). | `[x] Aprovado (BACKEND_PORT=8073, db/redis dedicados)` |
| **2** | **Versões-alvo de runtime e imagens Docker** | `python:3.12-slim`, `postgres:16-alpine`, `redis:7-alpine`, `node:20-alpine`, `Django>=5.1,<5.2`. | `[x] Aprovado` |
| **3** | **Criação de `.env` local na VM para validação** | Autorizar criação de `.env` local (ignorado pelo `.gitignore`) com credenciais temporárias de dev/teste para validar `docker compose up` e `pytest`. | `[x] Aprovado` |
| **4** | **Política de disco na VM (`6.8G` livres / `4.694GB` Build Cache)** | Limpeza de `4.694 GB` do Docker Build Cache executada antes da codificação para liberar espaço em `/`. | `[x] Aprovado (Build Cache 4.694 GB limpo)` |
| **5** | **Parâmetros iniciais de concorrência (20 atendentes)** | Dev: `uvicorn --reload`; Prod/base: `UVICORN_WORKERS=2`, `CELERY_CONCURRENCY=4`, `CONN_MAX_AGE=60`. | `[x] Aprovado` |
| **6** | **Aprovação global de `SPEC.md` e `DECISIONS.md` da v1 / Etapa 1** | Libera `be-coder`, `fe-coder` e `tester` em paralelo após respostas acima. | `[x] Aprovado` |
