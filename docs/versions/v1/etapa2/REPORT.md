# REPORT — v1 / Etapa 2: Autenticação JWT, Perfis (`Admin` x `Atendente`), Equipes, Zimbra SMTP, Disponibilidade e OpenAPI

**Versão:** `v1`  
**Etapa:** `etapa2`  
**Status:** `Concluído`  
**Fontes de Referência:** [`SPEC.md`](SPEC.md), [`DECISIONS.md`](DECISIONS.md) e [`AGENTS.md`](../../../../AGENTS.md)

---

## 1. Resumo do Que Foi Implementado

1. **Backend — Fundação de Erros, Configurações e OpenAPI (`apps/core/`, `config/`):**
   - Adicionadas `NotFoundDomainError` e `AuthenticationDomainError` em `backend/apps/core/exceptions.py` e implementado `domain_exception_handler` em `backend/apps/core/exception_handler.py` traduzindo exceções de domínio para `{code, message, details}`.
   - Adicionadas dependências `djangorestframework-simplejwt>=5.3,<6.0` e `drf-spectacular>=0.27,<1.0` em `backend/requirements.txt` e 9 variáveis aditivas em `.env.example` (preservando as 37 existentes).
   - Configurados `SIMPLE_JWT` (rotação e blacklist), `REST_FRAMEWORK` (`SessionAwareJWTAuthentication`, `AutoSchema`, `domain_exception_handler`), parâmetros de sessão/reset e `ENABLE_API_DOCS` (`True` em `development.py`, `False` padrão em `production.py`), mantendo `GET /api/health/` público (`AllowAny`, `authentication_classes = []`).
   - Registrado `SessionAwareJWTAuthenticationScheme(OpenApiAuthenticationExtension)` em `apps/accounts/schema.py` via `AccountsConfig.ready()` e rotas `/api/schema/`, `/api/docs/` e `/api/redoc/` em `config/urls.py`.

2. **Backend — Domínio `accounts`, Sessão no Redis, Reset OTP, RBAC e Equipes (`apps/accounts/`):**
   - Evoluído `accounts.User` via migração `0002_user_profile_security_reset_and_teams.py` (preservando `0001_initial.py` intacta): `USERNAME_FIELD = "email"` (login e recuperação), `username` obrigatório e único case-insensitive (`REQUIRED_FIELDS = ["username"]`), `role` (`ADMIN`, `AGENT`), `display_name`, `availability` (`ONLINE`, `BUSY`, `OFFLINE`), `signature`, `ui_settings`, `updated_at`, além de compatibilidade em `UserManager.create_user(username=..., password=...)` com a Etapa 1.
   - Criados `AuthSecuritySettings` (singleton com `CheckConstraint` `>= 5` minutos), `PasswordResetCode` (apenas `code_hash`), `Team` e `TeamMembership` (`D-01`), registrados no Django Admin (`admin.py`).
   - Implementados `SessionActivityService` (janela deslizante no Redis por `sid`), `SecuritySettingsService`, `AuthService`, `PasswordResetService` (anti-enumeração, cooldown, `register_post_commit` para `send_password_reset_code_email_task` sem logar OTP em claro), `AgentManagementService` (proteção transacional `select_for_update()` ao último `ADMIN` ativo), `ProfileService`, `AvailabilityService` e `TeamManagementService`.
   - Implementadas permissões `IsAdminUserRole`, `IsAgentOrAdmin`, `IsSelfOrAdmin` e endpoints `/api/v1/auth/*`, `/api/v1/profile/*`, `/api/v1/agents/*` (`IsAdminUserRole` em todos os métodos) e `/api/v1/teams/*` (`AGENT` restrito às equipes onde é membro e `403` em escrita).
   - Criados os comandos `create_initial_admin` (idempotente, sem senha hardcoded) e `test_smtp_connection` (verificação manual na VM).

3. **Frontend — `TokenStorage`, Serviços HTTP, Store, Permissões e Guards (`frontend/src/`):**
   - Criado `TokenStorage.js` com alternância entre `localStorage` (padrão) e `sessionStorage` (`expireOnTabClose=true`), limpeza cruzada do storage oposto e preservação do modo em `updateTokens()`.
   - Refinado `ApiClient.js` (`authExcludedEndpoints`, short-circuit em `session_inactivity_expired` e método `put()`).
   - Criados `httpClient.js`, `AuthService.js`, `AgentService.js`, `TeamService.js`, `auth.store.js` (expondo `username` e aplicando `session_policy`), `usePermissions.js`, guards no Vue Router (`router/index.js`, `router/routes.js`), integração em `main.js` e chaves `pt-BR` em `i18n/locales/pt-BR.json`.

4. **Suítes de Testes Automatizados (`backend/tests/etapa2/` e `frontend/src/tests/`):**
   - Criados 10 arquivos de teste no backend (`pytest`) e 5 novos arquivos de spec no frontend (`Vitest`), mantendo 100% dos testes da Etapa 1 verdes.

---

## 2. Arquivos Criados e Alterados por Papel

### `be-coder`
- **Alterados:**
  - `.env.example` (+9 variáveis aditivas)
  - `backend/requirements.txt` (`+djangorestframework-simplejwt>=5.3,<6.0`, `+drf-spectacular>=0.27,<1.0`)
  - `backend/config/urls.py`
  - `backend/config/settings/base.py`, `development.py`, `production.py`
  - `backend/apps/core/exceptions.py`
  - `backend/apps/accounts/apps.py`, `models.py`
  - `docs/versions/v1/MAP.md`
- **Criados:**
  - `backend/apps/core/exception_handler.py`
  - `backend/apps/accounts/admin.py`, `authentication.py`, `schema.py`, `permissions.py`, `tasks.py`, `serializers.py`, `views.py`, `urls.py`
  - `backend/apps/accounts/migrations/0002_user_profile_security_reset_and_teams.py`
  - `backend/apps/accounts/services/{__init__,session_service,auth_service,agent_service,profile_service,team_service}.py`
  - `backend/apps/accounts/management/__init__.py`, `management/commands/{__init__,create_initial_admin,test_smtp_connection}.py`
  - `docs/versions/v1/etapa2/REPORT.md`

### `fe-coder`
- **Alterados:**
  - `frontend/src/main.js`
  - `frontend/src/i18n/locales/pt-BR.json`
  - `frontend/src/router/routes.js`, `router/index.js`
  - `frontend/src/services/http/ApiClient.js`
- **Criados:**
  - `frontend/src/services/http/TokenStorage.js`, `httpClient.js`, `AuthService.js`, `AgentService.js`, `TeamService.js`
  - `frontend/src/stores/auth.store.js`
  - `frontend/src/composables/usePermissions.js`

### `tester` (execução paralela)
- **Criados (Backend):**
  - `backend/tests/etapa2/__init__.py`, `conftest.py`, `test_models_and_seed.py`, `test_auth_jwt.py`, `test_session_inactivity_and_settings.py`, `test_password_reset.py`, `test_profile_and_availability.py`, `test_agents_rbac.py`, `test_teams_rbac.py`, `test_openapi_schema.py`
- **Criados (Frontend):**
  - `frontend/src/tests/tokenStorage.spec.js`, `authService.spec.js`, `agentAndTeamService.spec.js`, `auth.store.spec.js`, `permissionsAndRouter.spec.js`

---

## 3. Ajustes Aplicados Durante a Etapa

1. **`TeamViewSet.get_queryset` (`backend/apps/accounts/views.py`):** adicionada guarda `if getattr(self, "swagger_fake_view", False) or not getattr(user, "is_authenticated", False): return base_qs.none()` para evitar erro com `AnonymousUser` durante a geração do schema OpenAPI.
2. **`PasswordResetService` (`backend/apps/accounts/services/auth_service.py`):** `_VerifyPasswordResetCodeOperation` e `_ConfirmPasswordResetOperation` passaram a retornar o erro de código inválido após persistir `attempts` e `invalidated_at`, evitando que `transaction.atomic()` de `BaseService` fizesse rollback da contagem de tentativas antes de `ValidationDomainError` ser lançada.
3. **Testes com `register_post_commit` (`backend/tests/etapa2/`):** aplicado `@pytest.mark.django_db(transaction=True)` nos testes de `test_password_reset.py`, `test_profile_and_availability.py` (`change-password`) e `test_agents_rbac.py` (`deactivate`) para disparar callbacks `transaction.on_commit`.
4. **Testes Frontend (`frontend/src/tests/`):** alinhadas expectativas de `AgentService.list` / `TeamService.list` em `agentAndTeamService.spec.js` e incluídas rotas `home` / `unauthorized` + `authStore.accessToken` em `permissionsAndRouter.spec.js`.
5. **Hardening SMTP (`test_smtp_connection.py` e `config/settings/base.py`):** adicionada flag `--allow-unauthenticated` e bloqueio contra falso positivo quando `EMAIL_BACKEND.endswith("smtp.EmailBackend")` está sem `EMAIL_HOST_USER`/`EMAIL_HOST_PASSWORD`, impressão de resumo sanitizado (sem `EMAIL_HOST_PASSWORD`), conversão de exceções `smtplib` (`SMTPAuthenticationError`, `SMTPSenderRefused`, `SMTPRecipientsRefused`, `SMTPException`/`OSError`) em `CommandError` claro, leitura de `EMAIL_USE_SSL` e `EMAIL_TIMEOUT` via variáveis de ambiente em `base.py`, e 4 novos testes unitários em `backend/tests/etapa2/test_models_and_seed.py`.

---

## 4. Resultados Reais Verificados

| Comando | Resultado Observado |
|---|---|
| `docker compose up -d --build backend celery_worker celery_beat` | Exit code `0` (`6/6` serviços `healthy` em `docker compose ps`) |
| `docker compose exec -T backend python manage.py migrate --noinput` | `No migrations to apply.` |
| `docker compose exec -T backend python manage.py check` | `System check identified no issues (0 silenced).` |
| `docker compose exec -T backend python manage.py makemigrations --check --dry-run` | `No changes detected` |
| `docker compose exec -T backend pytest -v` | **`51 passed in 6.16s`** (Etapa 1 + Etapa 2 + 4 testes de `test_smtp_connection`) |
| `docker compose exec -T frontend npm test -- --run` | **`Test Files 8 passed (8)` / `Tests 24 passed (24)`** (Etapa 1 + Etapa 2 100% verdes) |
| `docker compose exec -T frontend npm run build` | **`101 modules transformed`, `built in 3.08s`** (exit code `0`) |
| `docker compose exec -T backend python manage.py test_smtp_connection --check-only` | `Configuração SMTP: host=mailsmtp.manaus.am.gov.br, port=587, tls=True, ssl=False, from=licencas.ti@manaus.am.gov.br, auth_configured=True` / `Conexão SMTP validada em mailsmtp.manaus.am.gov.br:587 (auth_configured=True).` |
| `docker compose exec -T backend python manage.py test_smtp_connection --to lucas.pinto@manaus.am.gov.br` | Envio real SMTP Zimbra concluído (`sent=1`). |

---

## 5. Operação Manual na VM (SMTP Zimbra e Bootstrap Inicial)

Os testes automatizados usam `locmem.EmailBackend` (`mail.outbox`). Para validar o SMTP institucional do Zimbra e criar o administrador inicial na VM usando as credenciais do `.env` local:

> **Importante:** após preencher `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` e `DEFAULT_FROM_EMAIL` no `.env`, é obrigatório recriar os containers `backend` e `celery_worker` (`docker compose up -d backend celery_worker`) para carregar as novas variáveis de ambiente, e alinhar `DEFAULT_FROM_EMAIL` à conta autenticada no Zimbra.

```bash
# 0. Após atualizar credenciais SMTP no .env, recriar backend e celery_worker
docker compose up -d backend celery_worker

# 1. Validar conectividade SMTP sem enviar e-mail
docker compose exec backend python manage.py test_smtp_connection --check-only

# 2. Testar envio real para um destinatário autorizado
docker compose exec backend python manage.py test_smtp_connection --to <seu-email@manaus.am.gov.br>

# 3. Criar ou atualizar o administrador inicial (idempotente, sem senha hardcoded)
docker compose exec backend python manage.py create_initial_admin \
  --email <admin@manaus.am.gov.br> \
  --username <admin_username> \
  --password "<SENHA_SEGURA>" \
  --display-name "Administrador"
```

---

## 6. Mapas Atualizados e Pendências para a Etapa 3

- **Mapas (`MAP.md`):** sincronizados via `python3 scripts/update_maps.py --write`, descrições revisadas e validados com `python3 scripts/update_maps.py --check` (exit code `0`), preservando `referencias/MAP.md` intacto.
- **Próxima Etapa (Etapa 3):** Integração Evolution API (`EvolutionClient`), modelagem de `WhatsAppInstance` (`default_team` referenciando `accounts.Team` com `PROTECT`), criptografia de segredos e endpoints/webhooks de instância.
