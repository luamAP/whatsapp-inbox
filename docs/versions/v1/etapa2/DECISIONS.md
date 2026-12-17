# DECISIONS — v1 / Etapa 2: Autenticação JWT, Perfis (`Admin` x `Atendente`), Equipes, Zimbra SMTP, Disponibilidade e OpenAPI

**Versão:** `v1`  
**Etapa:** `etapa2`  
**Status:** `APROVADO (Gate AGENTS.md §3.2.3 concluído)`  
**Baseado em:** [`SPEC.md`](SPEC.md)

---

## 1. Síntese das Fontes, Continuidade das Etapas 0–1 e Neutralização de *Drifts*

Seguindo a hierarquia de fonte de verdade definida em [`AGENTS.md`](../../../../AGENTS.md) §2.3:

1. **Nível 1 (em construção / sujeito à aprovação no Gate):** este `DECISIONS.md`.
2. **Nível 2 (fonte consolidada do MVP):** [`docs/02-proposta-etapas.md`](../../../02-proposta-etapas.md) e [`docs/03-duvidas-em-aberto.md`](../../../03-duvidas-em-aberto.md).
3. **Nível 3 (referência técnica inicial):** [`docs/01-analise-chatwoot.md`](../../../01-analise-chatwoot.md), [`docs/analise/backend.md`](../../../analise/backend.md) e [`docs/analise/frontend.md`](../../../analise/frontend.md).

### 1.1 Continuidade das Etapas 0 e 1

- **Decisões herdadas:**
  - **`D-01`:** Antecipação de `Team` e `TeamMembership` + `/api/v1/teams/` para a Etapa 2, desbloqueando `WhatsAppInstance.default_team` na Etapa 3.
  - **`D-03`:** `AUTH_USER_MODEL = "accounts.User"` preservado com `migrations/0001_initial.py` intacta.
  - **`D-06`:** Antecipação de `drf-spectacular` (OpenAPI 3 / Swagger) para a Etapa 2 e padronização de enums persistidos/serializados em `UPPERCASE`.
- **Evidências da VM (`etapa0/REPORT.md` §3 `[6/7]`):** SMTP Zimbra validado em `mailsmtp.manaus.am.gov.br:587` (`STARTTLS`, certificado `*.manaus.am.gov.br`, `Verify return code: 0`).
- **Base da Etapa 1 (`etapa1/REPORT.md`):** `TimeStampedModel`, `DomainError` / `ValidationDomainError` / `PermissionDeniedError`, `BaseService`, `HealthCheckView` (`/api/health/`), `ApiClient.js` e suítes `backend/tests/etapa1/` (17 testes) e `frontend/src/tests/` (10 testes).

### 1.2 Neutralização de *Drifts*

| Tema | *Drift* nos Docs Iniciais | Posição Adotada na Etapa 2 |
|---|---|---|
| **Login por `email` vs reconhecimento por `username`** | `02-proposta` não separava o identificador de entrada do identificador interno | `email` (`USERNAME_FIELD`) é usado **exclusivamente** para login e recuperação de senha; `username` (único case-insensitive, obrigatório) é o identificador principal de reconhecimento dentro do sistema. |
| **Expiração por inatividade vs TTL dos tokens** | `JWT_ACCESS_TOKEN_MINUTES` e `JWT_REFRESH_TOKEN_DAYS` sozinhos não encerram sessão ociosa | Controle *sliding window* no Redis por `sid` (`SessionActivityService` + `SessionAwareJWTAuthentication`), rejeitando `access` e `refresh` após inatividade com `401` `session_inactivity_expired`. |
| **Recuperação de senha (link vs código por e-mail)** | `DECISIONS.md` inicial previa link com `uid`/`token` + `FRONTEND_BASE_URL` | Substituído por código de verificação (`PasswordResetCode` com `code_hash`) enviado via SMTP Zimbra e validado em `/password-reset/verify/` + `/password-reset/confirm/` (remove `FRONTEND_BASE_URL` e `PASSWORD_RESET_TIMEOUT_SECONDS`). |
| **Persistência JWT no frontend (`TokenStorage`)** | `ApiClient` recebia callbacks simples sem classe dedicada para alternar storage | Encapsular em `TokenStorage.js` suportando `localStorage` (padrão) e `sessionStorage` quando `AuthSecuritySettings.expire_session_on_tab_close=true` no login. |
| **Extensão OpenAPI para autenticação customizada** | `drf-spectacular` não reconhece subclasses customizadas de `JWTAuthentication` sem extensão | Registrar `SessionAwareJWTAuthenticationScheme(OpenApiAuthenticationExtension)` em `apps/accounts/schema.py` via `AccountsConfig.ready()`. |
| **Compatibilidade com `test_core_poo.py` (Etapa 1)** | `backend/tests/etapa1/test_core_poo.py` L56 e L75 chamam `User.objects.create_user(username=..., password=...)` sem `email` | Em `UserManager.create_user`, se `email` for omitido na chamada Python direta com `username`, gerar fallback `f"{username}@local.invalid"` apenas para manter regressão zero na Etapa 1; na camada REST (`AgentManagementService`/serializers), `email` e `username` são estritamente obrigatórios e validados. |
| **Rota de perfil (`/profile/` vs `/me`) e Enums** | `02-proposta` alternava `/profile/` e `/me`; docs antigos usavam lowercase | Padronizar `/api/v1/profile/` (`GET`, `PATCH`), `/availability/` (`PATCH`), `/change-password/` (`POST`) e enums `UPPERCASE` (`ADMIN`, `AGENT`, `ONLINE`, `BUSY`, `OFFLINE`). |

---

## 2. Arquitetura e Árvore Exata de Arquivos a Criar/Alterar na Etapa 2

```text
/home/luan/whatsapp-inbox/
├── .env.example                                              # [ALTERAR] 9 variáveis aditivas (JWT, inatividade, OTP, docs)
├── backend/
│   ├── requirements.txt                                      # [ALTERAR] +djangorestframework-simplejwt, +drf-spectacular
│   ├── config/
│   │   ├── urls.py                                           # [ALTERAR] +/api/v1/, +/api/schema/, +/api/docs/, +/api/redoc/
│   │   └── settings/
│   │       ├── base.py                                       # [ALTERAR] SIMPLE_JWT, SPECTACULAR_SETTINGS, EXCEPTION_HANDLER, EMAIL_*, SESSION_*, PASSWORD_RESET_*
│   │       ├── development.py                                # [ALTERAR] ENABLE_API_DOCS default True
│   │       └── production.py                                 # [ALTERAR] ENABLE_API_DOCS default False
│   ├── apps/
│   │   ├── core/
│   │   │   ├── exceptions.py                                 # [ALTERAR] +NotFoundDomainError, +AuthenticationDomainError
│   │   │   └── exception_handler.py                          # [CRIAR] domain_exception_handler para DRF
│   │   └── accounts/
│   │       ├── apps.py                                       # [ALTERAR] ready() registrando apps.accounts.schema
│   │       ├── admin.py                                      # [CRIAR] Admin de User, AuthSecuritySettings, PasswordResetCode, Team, TeamMembership
│   │       ├── authentication.py                             # [CRIAR] SessionAwareJWTAuthentication
│   │       ├── schema.py                                     # [CRIAR] SessionAwareJWTAuthenticationScheme (OpenAPI)
│   │       ├── models.py                                     # [ALTERAR] UserRole, UserAvailability, UserManager, User, AuthSecuritySettings, PasswordResetCode, Team, TeamMembership
│   │       ├── migrations/
│   │       │   └── 0002_user_profile_security_reset_and_teams.py  # [CRIAR] Nova migração (preserva 0001_initial.py)
│   │       ├── permissions.py                                # [CRIAR] IsAdminUserRole, IsAgentOrAdmin, IsSelfOrAdmin
│   │       ├── tasks.py                                      # [CRIAR] send_password_reset_code_email_task (Celery)
│   │       ├── serializers.py                                # [CRIAR] Serializers de Auth, SecuritySettings, PasswordReset, Profile, Agent e Team
│   │       ├── views.py                                      # [CRIAR] AuthViewSet, AuthSecuritySettingsView, ProfileView, AgentViewSet, TeamViewSet
│   │       ├── urls.py                                       # [CRIAR] Roteamento /api/v1/
│   │       ├── services/
│   │       │   ├── __init__.py                               # [CRIAR]
│   │       │   ├── session_service.py                        # [CRIAR] SessionActivityService, SecuritySettingsService
│   │       │   ├── auth_service.py                           # [CRIAR] AuthService, PasswordResetService
│   │       │   ├── agent_service.py                          # [CRIAR] AgentManagementService
│   │       │   ├── profile_service.py                        # [CRIAR] ProfileService, AvailabilityService
│   │       │   └── team_service.py                           # [CRIAR] TeamManagementService
│   │       └── management/
│   │           ├── __init__.py                               # [CRIAR]
│   │           └── commands/
│   │               ├── __init__.py                           # [CRIAR]
│   │               ├── create_initial_admin.py               # [CRIAR] Bootstrap idempotente de ADMIN
│   │               └── test_smtp_connection.py               # [CRIAR] Verificação manual SMTP Zimbra na VM
│   └── tests/
│       └── etapa2/                                           # [CRIAR — Posse exclusiva do tester]
│           ├── __init__.py
│           ├── conftest.py
│           ├── test_models_and_seed.py
│           ├── test_auth_jwt.py
│           ├── test_session_inactivity_and_settings.py
│           ├── test_password_reset.py
│           ├── test_profile_and_availability.py
│           ├── test_agents_rbac.py
│           ├── test_teams_rbac.py
│           └── test_openapi_schema.py
└── frontend/
    └── src/
        ├── main.js                                           # [ALTERAR] Inicializa httpClient + setupRouterGuards
        ├── i18n/
        │   └── locales/
        │       └── pt-BR.json                                # [ALTERAR] Chaves de auth, inatividade, código reset, perfil, disponibilidade
        ├── router/
        │   ├── routes.js                                     # [ALTERAR] Metadados de auth/roles e rotas base
        │   └── index.js                                      # [ALTERAR] setupRouterGuards(router, getAuthStore)
        ├── services/
        │   └── http/
        │       ├── ApiClient.js                              # [ALTERAR] authExcludedEndpoints, short-circuit inatividade + método put()
        │       ├── TokenStorage.js                           # [CRIAR] Dual storage (localStorage / sessionStorage)
        │       ├── httpClient.js                             # [CRIAR] Instância compartilhada configurável
        │       ├── AuthService.js                            # [CRIAR]
        │       ├── AgentService.js                           # [CRIAR]
        │       └── TeamService.js                            # [CRIAR]
        ├── stores/
        │   └── auth.store.js                                 # [CRIAR] Estado JWT, username, role, availability, TokenStorage
        ├── composables/
        │   └── usePermissions.js                             # [CRIAR] isAdmin, isAgent, hasRole, canAccessRoute
        └── tests/                                            # [CRIAR — Posse exclusiva do tester]
            ├── tokenStorage.spec.js
            ├── authService.spec.js
            ├── agentAndTeamService.spec.js
            ├── auth.store.spec.js
            └── permissionsAndRouter.spec.js
```

---

## 3. Especificação Técnica Detalhada por Camada

### 3.1 `.env.example` e Rebuild Docker

Adicionar ao final de `.env.example` (preservando todas as 37 chaves já validadas por `backend/tests/etapa1/test_infra_hygiene.py`):

```env
# --- Autenticação JWT / Sessão / Reset de Senha / OpenAPI (Etapa 2) ---
JWT_ACCESS_TOKEN_MINUTES=30
JWT_REFRESH_TOKEN_DAYS=7
SESSION_INACTIVITY_TIMEOUT_MINUTES=60
EXPIRE_SESSION_ON_TAB_CLOSE=false
PASSWORD_RESET_CODE_LENGTH=6
PASSWORD_RESET_CODE_TTL_MINUTES=15
PASSWORD_RESET_MAX_ATTEMPTS=5
PASSWORD_RESET_RESEND_COOLDOWN_SECONDS=60
ENABLE_API_DOCS=true
```

> **Nota operacional pós-aprovação:** como `backend/requirements.txt` receberá `djangorestframework-simplejwt` e `drf-spectacular`, após a codificação será obrigatório reconstruir as imagens Python (`docker compose up -d --build backend celery_worker celery_beat`) e aplicar `python manage.py migrate`.

### 3.2 Backend (`config/`, `apps/core/`, `apps/accounts/`)

#### Dependências (`backend/requirements.txt`)
- `djangorestframework-simplejwt>=5.3,<6.0`
- `drf-spectacular>=0.27,<1.0`

#### Configurações (`config/settings/base.py`, `development.py`, `production.py`)
- `THIRD_PARTY_APPS`: incluir `"rest_framework_simplejwt.token_blacklist"` e `"drf_spectacular"`.
- `REST_FRAMEWORK`:
  - `DEFAULT_AUTHENTICATION_CLASSES`: `["apps.accounts.authentication.SessionAwareJWTAuthentication"]`
  - `DEFAULT_PERMISSION_CLASSES`: `["rest_framework.permissions.IsAuthenticated"]`
  - `DEFAULT_SCHEMA_CLASS`: `"drf_spectacular.openapi.AutoSchema"`
  - `EXCEPTION_HANDLER`: `"apps.core.exception_handler.domain_exception_handler"`
- `SIMPLE_JWT`:
  - `ACCESS_TOKEN_LIFETIME = timedelta(minutes=int(os.environ.get("JWT_ACCESS_TOKEN_MINUTES", "30")))`
  - `REFRESH_TOKEN_LIFETIME = timedelta(days=int(os.environ.get("JWT_REFRESH_TOKEN_DAYS", "7")))`
  - `ROTATE_REFRESH_TOKENS = True`, `BLACKLIST_AFTER_ROTATION = True`, `UPDATE_LAST_LOGIN = True`, `AUTH_HEADER_TYPES = ("Bearer",)`.
- `SESSION_INACTIVITY_TIMEOUT_MINUTES = max(5, int(os.environ.get("SESSION_INACTIVITY_TIMEOUT_MINUTES", "60")))`
- `EXPIRE_SESSION_ON_TAB_CLOSE = os.environ.get("EXPIRE_SESSION_ON_TAB_CLOSE", "false").lower() == "true"`
- `PASSWORD_RESET_CODE_LENGTH = int(os.environ.get("PASSWORD_RESET_CODE_LENGTH", "6"))`
- `PASSWORD_RESET_CODE_TTL_MINUTES = int(os.environ.get("PASSWORD_RESET_CODE_TTL_MINUTES", "15"))`
- `PASSWORD_RESET_MAX_ATTEMPTS = int(os.environ.get("PASSWORD_RESET_MAX_ATTEMPTS", "5"))`
- `PASSWORD_RESET_RESEND_COOLDOWN_SECONDS = int(os.environ.get("PASSWORD_RESET_RESEND_COOLDOWN_SECONDS", "60"))`
- `EMAIL_BACKEND` padrão em `base.py`: `"django.core.mail.backends.smtp.EmailBackend"`, `EMAIL_TIMEOUT = 15` (mantendo `locmem.EmailBackend` em `test.py`).
- `ENABLE_API_DOCS`: `True` em `development.py`, `False` por padrão em `production.py` (lido de env).
- `SPECTACULAR_SETTINGS`: título `"WhatsApp Inbox API"`, versão `"1.0.0"`, `SERVE_INCLUDE_SCHEMA = False`, security scheme Bearer JWT.

#### Exceções de Domínio e Handler DRF (`apps/core/`)
- `apps/core/exceptions.py`: adicionar `NotFoundDomainError(DomainError)` e `AuthenticationDomainError(DomainError)`.
- `apps/core/exception_handler.py`: `domain_exception_handler(exc, context)` traduz `ValidationDomainError` → `400`, `AuthenticationDomainError` → `401`, `PermissionDeniedError` → `403`, `NotFoundDomainError` → `404`, `DomainError` → `400` no formato `{"code": exc.code, "message": exc.message, "details": exc.details}`.

#### Models e Constraints (`apps/accounts/models.py`)
- `UserRole(models.TextChoices)`: `ADMIN = "ADMIN", "Administrador"`, `AGENT = "AGENT", "Atendente"`.
- `UserAvailability(models.TextChoices)`: `ONLINE = "ONLINE", "Online"`, `BUSY = "BUSY", "Ocupado"`, `OFFLINE = "OFFLINE", "Offline"`.
- `UserManager(BaseUserManager)`:
  - `create_user(email=None, password=None, **extra_fields)`: normaliza `email` (com fallback `f"{username}@local.invalid"` apenas se `email` omitido com `username` em chamadas diretas da Etapa 1), exige/normaliza `username` (derivando de `email` apenas se omitido em chamadas internas), define hash de senha e salva.
  - `create_superuser(email=None, password=None, **extra_fields)`: define `role = UserRole.ADMIN`, `is_staff = True`, `is_superuser = True`, `is_active = True`.
- `User(AbstractUser)`:
  - `email = models.EmailField(unique=True)`
  - `username = models.CharField(max_length=150, unique=True)`
  - `role = models.CharField(max_length=16, choices=UserRole.choices, default=UserRole.AGENT, db_index=True)`
  - `display_name = models.CharField(max_length=150, blank=True, default="")`
  - `availability = models.CharField(max_length=16, choices=UserAvailability.choices, default=UserAvailability.OFFLINE, db_index=True)`
  - `signature = models.TextField(blank=True, default="")`
  - `ui_settings = models.JSONField(default=dict, blank=True)`
  - `updated_at = models.DateTimeField(auto_now=True)`
  - `USERNAME_FIELD = "email"`, `REQUIRED_FIELDS = ["username"]`, `objects = UserManager()`.
  - `Meta.constraints`: `UniqueConstraint(Lower("email"), name="uq_accounts_user_email_ci")`, `UniqueConstraint(Lower("username"), name="uq_accounts_user_username_ci")`.
- `AuthSecuritySettings(TimeStampedModel)`:
  - `singleton_key = models.PositiveSmallIntegerField(default=1, unique=True, editable=False)`
  - `expire_session_on_tab_close = models.BooleanField(default=False)`
  - `session_inactivity_timeout_minutes = models.PositiveIntegerField(default=60)`
  - `Meta.constraints`: `CheckConstraint(check=Q(session_inactivity_timeout_minutes__gte=5), name="ck_accounts_security_inactivity_min_5")`.
- `PasswordResetCode(TimeStampedModel)`:
  - `user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="password_reset_codes")`
  - `code_hash = models.CharField(max_length=128)`
  - `expires_at = models.DateTimeField(db_index=True)`
  - `used_at = models.DateTimeField(null=True, blank=True)`
  - `invalidated_at = models.DateTimeField(null=True, blank=True)`
  - `attempts = models.PositiveSmallIntegerField(default=0)`
  - `max_attempts = models.PositiveSmallIntegerField(default=5)`
- `Team(TimeStampedModel)` e `TeamMembership(TimeStampedModel)`:
  - `Team`: `name`, `description`, `is_active`, `members` (`ManyToManyField` through `TeamMembership`), `UniqueConstraint(Lower("name"), name="uq_accounts_team_name_ci")`.
  - `TeamMembership`: `team`, `user`, `UniqueConstraint(fields=["team", "user"], name="uq_accounts_team_membership")`.

#### Autenticação e Sessão Ociosa (`authentication.py`, `session_service.py`, `schema.py`)
- `SessionActivityService`:
  - Chaves Redis: `auth:session:active:{sid}` (valor `str(user_id)`, TTL = `timeout_minutes * 60`) e `auth:user:sessions:{user_id}` (`SET` de `sid` ativos).
  - `create_session(user_id: int) -> str`: gera `sid = uuid4().hex`, grava no Redis com TTL configurado em `AuthSecuritySettings` (ou fallback `.env`).
  - `touch_session(user_id: int, sid: str) -> None`: verifica existência de `auth:session:active:{sid}` pertencente ao `user_id`; se ausente/expirada lança `AuthenticationDomainError(code="session_inactivity_expired", message=...)`; caso contrário renova TTL (*sliding window*).
  - `revoke_session(user_id: int, sid: str) -> None` e `revoke_all_user_sessions(user_id: int) -> None`.
- `SessionAwareJWTAuthentication(JWTAuthentication)`:
  - Valida o token JWT padrão e em seguida extrai `sid = validated_token.get("sid")`, chamando `SessionActivityService().touch_session(user.id, sid)`.
  - Se `sid` estiver ausente ou expirado no Redis, levanta `AuthenticationFailed({"code": "session_inactivity_expired", "detail": ...})` resultando em HTTP `401`.
- `SessionAwareJWTAuthenticationScheme(OpenApiAuthenticationExtension)` em `apps/accounts/schema.py` (registrado via `AccountsConfig.ready()`).

#### Services POO (`apps/accounts/services/`)
1. `AuthService`:
   - `login(email: str, password: str) -> dict`: autentica por `email__iexact`, valida `is_active`, cria `sid` via `SessionActivityService.create_session(user.id)`, emite `RefreshToken` + `access` com claim `token["sid"] = sid`, lê `SecuritySettingsService.get_settings()` e retorna `{access, refresh, user, session_policy}`.
   - `refresh_tokens(refresh_token: str) -> dict`: valida `RefreshToken`, extrai `sid`, chama `SessionActivityService.touch_session(user_id, sid)` (falha `401` `session_inactivity_expired` se ocioso), rotaciona refresh preservando `sid` no novo par e retorna `{access, refresh}`.
   - `logout(refresh_token: str | None, user_id: int | None = None, sid: str | None = None) -> None`: coloca `refresh_token` na blacklist e revoga `sid` no Redis.
2. `SecuritySettingsService`:
   - `get_settings() -> AuthSecuritySettings` (carrega ou inicializa singleton com defaults de `.env`).
   - `update_settings(*, expire_session_on_tab_close: bool | None = None, session_inactivity_timeout_minutes: int | None = None) -> AuthSecuritySettings`.
3. `PasswordResetService`:
   - `request_reset(email: str) -> None`: sempre retorna `None` (view responde `200` genérico). Para usuário ativo existente: verifica cooldown (`PASSWORD_RESET_RESEND_COOLDOWN_SECONDS`), invalida códigos anteriores (`invalidated_at=now`), gera código numérico aleatório (`secrets.choice`), armazena `make_password(code)` em `PasswordResetCode` com `expires_at` e `max_attempts`, e agenda `send_password_reset_code_email_task.delay(...)` via `register_post_commit`.
   - `verify_code(email: str, code: str) -> dict`: verifica código ativo mais recente; se incorreto incrementa `attempts` (invalidando se `attempts >= max_attempts`) e lança `ValidationDomainError`; se válido retorna `{"valid": True, "expires_at": ...}` sem marcar `used_at`.
   - `confirm_reset(email: str, code: str, new_password: str) -> None`: valida código ativo + `validate_password(new_password, user)`, atualiza senha, marca `used_at=now`, revoga todos os `OutstandingToken` e chama `SessionActivityService.revoke_all_user_sessions(user.id)`.
4. `AgentManagementService`, `ProfileService`, `AvailabilityService`, `TeamManagementService`:
   - `AgentManagementService.create_agent` exige `email`, `username` e `password` (e opcionalmente `display_name`, `role`, `signature`, `is_active`).
   - `update_agent` e `deactivate_agent` mantêm proteção transacional (`select_for_update()`) contra desativação/rebaixamento do último `ADMIN` ativo (`last_admin_protected`) e revogam refresh tokens + sessões Redis ao desativar.
   - `ProfileService.update_profile` permite apenas `display_name`, `first_name`, `last_name`, `signature`, `ui_settings`, `availability` (nunca `role`, `is_active`, `email`, `username`).
   - `ProfileService.change_password` valida senha atual, atualiza senha e revoga refresh tokens + sessões Redis.
   - `TeamManagementService`: CRUD completo de `Team` e gestão de `TeamMembership`.

#### Permissões e Endpoints (`permissions.py`, `views.py`, `config/urls.py`)
- `AgentViewSet`: `permission_classes = [IsAdminUserRole]` em **todas** as ações (inclusive `list` e `retrieve`; `AGENT` recebe `403`).
- `TeamViewSet`:
  - `get_permissions()`: `list`/`retrieve` → `[IsAgentOrAdmin]`; `create`/`update`/`partial_update`/`destroy`/actions de membros → `[IsAdminUserRole]`.
  - `get_queryset()`: se `request.user.role == UserRole.ADMIN` retorna `Team.objects.all()`; se `AGENT`, retorna `Team.objects.filter(memberships__user=request.user).distinct()`.
- `AuthSecuritySettingsView`: `GET`/`PATCH /api/v1/auth/settings/`, `permission_classes = [IsAdminUserRole]`.
- OpenAPI (`/api/schema/`, `/api/docs/`, `/api/redoc/`): registrados em `config/urls.py` quando `settings.ENABLE_API_DOCS` for `True`; `permission_classes = [AllowAny]` se `settings.DEBUG` for `True`, caso contrário `[IsAdminUserRole]`.

#### Management Commands (`apps/accounts/management/commands/`)
- `create_initial_admin.py`: flags `--email`, `--username`, `--password`, `--display-name`, `--reset-password` + env vars `INITIAL_ADMIN_EMAIL`, `INITIAL_ADMIN_USERNAME`, `INITIAL_ADMIN_PASSWORD`, `INITIAL_ADMIN_DISPLAY_NAME`. Sem senha hardcoded.
- `test_smtp_connection.py`: flags `--to` e `--check-only` para teste manual na VM usando configurações SMTP do `.env` local (sem credenciais hardcoded).

### 3.3 Frontend (`frontend/src/`)

- **`TokenStorage.js`:**
  - Classe `TokenStorage({ localStorageImpl, sessionStorageImpl } = {})` com chaves `whatsapp_inbox_access_token`, `whatsapp_inbox_refresh_token`, `whatsapp_inbox_storage_mode` (`"local"` | `"session"`).
  - Métodos: `setTokens({ access, refresh }, { expireOnTabClose = false } = {})`, `updateTokens({ access, refresh })` (preserva o modo ativo durante refresh), `getAccessToken()`, `getRefreshToken()`, `getMode()`, `clear()`.
  - Ao gravar em um storage (`session` quando `expireOnTabClose=true`, `local` quando `false`), limpa obrigatoriamente as chaves do storage oposto.
- **`ApiClient.js`:**
  - `authExcludedEndpoints` padrão: `["/v1/auth/login/", "/v1/auth/refresh/", "/v1/auth/password-reset/", "/v1/auth/password-reset/verify/", "/v1/auth/password-reset/confirm/"]`.
  - Se resposta `401` tiver `code === "session_inactivity_expired"`, aciona `onAuthFailure(apiError)` imediatamente sem tentar `/refresh/`.
  - Adiciona método `put(path, data = {}, config = {})`, mantendo `apiClient.spec.js` da Etapa 1 100% compatível.
- **`httpClient.js`, `AuthService.js`, `AgentService.js`, `TeamService.js`, `auth.store.js`, `usePermissions.js`:**
  - `AuthService` expõe `login`, `refresh`, `logout`, `requestPasswordReset`, `verifyPasswordResetCode`, `confirmPasswordReset`, `getProfile`, `updateProfile`, `updateAvailability`, `changePassword`, `getSecuritySettings`, `updateSecuritySettings`.
  - `auth.store.js` usa `TokenStorage`, identifica o usuário pelo `username` (`currentUsername` getter), aplica `session_policy.expire_session_on_tab_close` no `login()` e limpa a sessão no `logout()` / `onAuthFailure`.

### 3.4 Mapas a Criar/Atualizar na Execução Pós-Aprovação (`AGENTS.md` §1.3 e §1.5)

Sincronizar com `python3 scripts/update_maps.py --write`, refinar descrições geradas e validar com `python3 scripts/update_maps.py --check` (`exit 0`).

---

## 4. Plano de Testes Obrigatórios (Execução em Paralelo Pós-Aprovação)

### 4.1 Backend (`backend/tests/etapa2/` via `docker compose exec -T backend pytest`)

1. **`test_models_and_seed.py`:** `email` e `username` únicos case-insensitive, `USERNAME_FIELD == "email"`, `AuthSecuritySettings` singleton + constraint `>= 5`, `PasswordResetCode`, `Team`/`TeamMembership`, `createsuperuser` com `role=ADMIN`, `create_initial_admin` idempotente, e teste unitário com mock/locmem de `test_smtp_connection` (nota: teste manual contra SMTP real na VM ocorre separadamente via CLI).
2. **`test_auth_jwt.py`:** login por `email` retornando `{access, refresh, user, session_policy}` (com `username` presente em `user`), senha inválida (`401`), usuário inativo (`401`), refresh com rotação e blacklist (`200` → antigo `401`), logout (`200`/`204` + blacklist), ausência de `/signup/` (`404`).
3. **`test_session_inactivity_and_settings.py`:** criação de sessão `sid` no Redis no login, renovação *sliding* do TTL em requisição autenticada, expiração por ociosidade retornando `401` `session_inactivity_expired` em requisição autenticada e em `/refresh/`, revogação no logout, `GET/PATCH /api/v1/auth/settings/` restrito a `ADMIN` (`AGENT` → `403`, validação `< 5` min → `400`).
4. **`test_password_reset.py`:** resposta genérica `200` para e-mail existente e inexistente, envio do código em `locmem.EmailBackend`, cooldown de reenvio, `/password-reset/verify/` válido/inválido, bloqueio após `max_attempts`, `/password-reset/confirm/` redefinindo senha (uso único) e revogando refresh tokens + sessões Redis.
5. **`test_profile_and_availability.py`:** `GET`/`PATCH /api/v1/profile/`, proteção contra alteração de `role`/`is_active`/`email`/`username`, `PATCH /api/v1/profile/availability/` (`ONLINE`/`BUSY`/`OFFLINE` + inválido), `POST /api/v1/profile/change-password/` revogando sessões anteriores.
6. **`test_agents_rbac.py`:** `ADMIN` cria/edita/ativa/desativa atendentes (`201`/`200`), `AGENT` recebe `403` em **todos** os métodos de `/api/v1/agents/` (inclusive `GET`), bloqueio transacional do último `ADMIN` ativo (`last_admin_protected`), revogação de tokens/sessões ao desativar.
7. **`test_teams_rbac.py`:** `ADMIN` CRUD completo + membros; `AGENT` em `GET /api/v1/teams/` vê **apenas** equipes das quais é membro (`404` em equipe não vinculada) e recebe `403` em toda escrita (`POST`/`PATCH`/`PUT`/`DELETE`/`/members/`).
8. **`test_openapi_schema.py`:** `/api/schema/` e `/api/docs/` em `development`/`test` (`200`), bloqueio/restrição em `production` (`ENABLE_API_DOCS=false` vs `IsAdminUserRole`) e ausência de warnings de extensão de autenticação.
9. **Regressão Etapa 1:** todos os 17 testes de `backend/tests/etapa1/` permanecem 100% verdes.

### 4.2 Frontend (`frontend/src/tests/` via `docker compose exec -T frontend npm test -- --run`)

1. **`tokenStorage.spec.js`:** `localStorage` padrão, `sessionStorage` com `expireOnTabClose=true`, limpeza cruzada do storage oposto, preservação do modo durante `updateTokens()` no refresh, leitura e `clear()`.
2. **`authService.spec.js`:** login, refresh, logout, `requestPasswordReset`, `verifyPasswordResetCode`, `confirmPasswordReset`, profile, availability, `getSecuritySettings`, `updateSecuritySettings`, não disparo de refresh em `401` de `/login/` e `/password-reset/verify/`, e short-circuit em `session_inactivity_expired`.
3. **`agentAndTeamService.spec.js`:** métodos de `AgentService` e `TeamService`.
4. **`auth.store.spec.js`:** `login` aplicando `session_policy.expire_session_on_tab_close`, `logout`, `initSession`, `fetchProfile`, `updateAvailability`, `clearSession`, getters `isAdmin`/`isAgent`/`isAuthenticated`/`username`.
5. **`permissionsAndRouter.spec.js`:** `usePermissions` e navigation guards (`requiresAuth`, `guestOnly`, `meta.roles`).
6. **Regressão Etapa 1 + Build:** os 3 arquivos de teste da Etapa 1 (10 testes) e `npm run build` permanecem 100% verdes.

---

## 5. Divisão Estrita de Propriedade de Arquivos (`AGENTS.md` §3.2.4)

| Papel | Arquivos Exclusivos | Proibições |
|---|---|---|
| **`be-coder`** | `.env.example`, `backend/requirements.txt`, `backend/config/*`, `backend/apps/core/*`, `backend/apps/accounts/*`, migração `0002_*`, atualização final de mapas e `docs/versions/v1/etapa2/REPORT.md` (pós-testes verdes) | Não edita `backend/tests/*`, `frontend/*` nem `referencias/*` |
| **`fe-coder`** | `frontend/src/main.js`, `frontend/src/i18n/locales/pt-BR.json`, `frontend/src/router/*`, `frontend/src/services/http/*`, `frontend/src/stores/auth.store.js`, `frontend/src/composables/usePermissions.js` | Não edita `frontend/src/tests/*`, `backend/*`, `.env.example` nem `referencias/*` |
| **`tester` (paralelo)** | **EXCLUSIVAMENTE** `backend/tests/etapa2/*` e os novos specs em `frontend/src/tests/` (`tokenStorage.spec.js`, `authService.spec.js`, `agentAndTeamService.spec.js`, `auth.store.spec.js`, `permissionsAndRouter.spec.js`) | **Nunca** edita código de produção, `.env.example`, `backend/tests/etapa1/*` nem specs existentes da Etapa 1 |

---

## 6. Checklist de Aprovação Humana (Gate [`AGENTS.md`](../../../../AGENTS.md) §3.2.3)

| # | Item / Lacuna (`SPEC.md` §7) | Decisão / Opção Recomendada | Status |
|---|---|---|---|
| **1** | **Identificador de login vs reconhecimento interno** | `email` exclusivo para login/recuperação; `username` para reconhecimento interno no sistema. | `[x] Confirmado pelo usuário` |
| **2** | **TTL JWT e expiração de sessão por inatividade** | `JWT_ACCESS_TOKEN_MINUTES=30`, `JWT_REFRESH_TOKEN_DAYS=7` + controle *sliding* de inatividade no Redis (`SessionActivityService`) + `AuthSecuritySettings`. | `[x] Confirmado pelo usuário` |
| **3** | **Recuperação de senha por código via e-mail** | Código enviado via SMTP Zimbra e validado na plataforma (`/password-reset/`, `/verify/`, `/confirm/`). | `[x] Confirmado pelo usuário` |
| **4** | **RBAC (`AGENT` em `/agents/`, `/teams/` e OpenAPI)** | `4a`: `AGENT` recebe `403` em todo `/api/v1/agents/`; `4b`: `AGENT` faz `GET` apenas em suas equipes (`403` em escrita); `4c`: OpenAPI aberto em dev e restrito a `ADMIN` ou desativado em prod. | `[x] Confirmado pelo usuário` |
| **5** | **Frontend escopo Etapa 2 e `TokenStorage`** | Serviços/store/guards/Vitest sem telas visuais; classe `TokenStorage` suportando `localStorage` (padrão) e `sessionStorage` via `expire_session_on_tab_close` do Admin. | `[x] Confirmado pelo usuário` |
| **6** | **Bootstrap `create_initial_admin` e SMTP Zimbra** | `create_initial_admin` sem senha hardcoded; `locmem` no `pytest` + comando manual `test_smtp_connection` na VM com `.env` local. | `[x] Confirmado pelo usuário` |
| **A** | **Tempo padrão de inatividade (`SESSION_INACTIVITY_TIMEOUT_MINUTES`)** | Padrão **`60` minutos** (mínimo `5` min, configurável via `.env` e editável pelo Admin em `/api/v1/auth/settings/`). | `[x] Aprovado pelo usuário` |
| **B** | **Parâmetros do código de recuperação por e-mail** | Código numérico de **`6` dígitos**, validade **`15` minutos**, máximo **`5` tentativas** e cooldown **`60` segundos** entre reenvios. | `[x] Aprovado pelo usuário` |
| **C** | **Aprovação final de `SPEC.md` e `DECISIONS.md` revisados** | Libera execução paralela (`be-coder`, `fe-coder`, `tester`, `verifier`) em `/swarm`. | `[x] Aprovado pelo usuário` |
