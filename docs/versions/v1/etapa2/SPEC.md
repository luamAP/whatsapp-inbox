# SPEC — v1 / Etapa 2: Autenticação JWT, Perfis (`Admin` x `Atendente`), Equipes, Zimbra SMTP, Disponibilidade e OpenAPI

**Versão:** `v1`  
**Etapa:** `etapa2`  
**Status:** `Aprovado (Gate AGENTS.md §3.2.3 concluído)`  
**Fontes de Referência:** [`02-proposta-etapas.md`](../../../02-proposta-etapas.md), [`03-duvidas-em-aberto.md`](../../../03-duvidas-em-aberto.md), [`etapa0/DECISIONS.md`](../etapa0/DECISIONS.md) (`D-01`, `D-03`, `D-06`), [`etapa0/REPORT.md`](../etapa0/REPORT.md) (§3 `[6/7]`), [`etapa1/DECISIONS.md`](../etapa1/DECISIONS.md) e [`etapa1/REPORT.md`](../etapa1/REPORT.md)

---

## 1. Identificação e Objetivo da Etapa 2 (`v1`)

Implementar o domínio de usuários, autenticação via **JWT** (`access` + `refresh` com rotação, blacklist no logout e **expiração de sessão por inatividade no Redis**), controle de acesso estrito para **Administrador (`ADMIN`)** e **Atendente (`AGENT`)**, identificação de login por **`email`** com reconhecimento interno por **`username`**, gestão administrativa de atendentes (com salvaguarda do último administrador ativo), perfil próprio com **disponibilidade** (`ONLINE`, `BUSY`, `OFFLINE`), assinatura de mensagens e preferências de UI (`ui_settings`), configurações de segurança de sessão gerenciadas pelo Admin (`expire_session_on_tab_close` e tempo de inatividade), fluxo **"Esqueci minha senha"** por **código de verificação enviado via SMTP institucional do Zimbra** (`mailsmtp.manaus.am.gov.br:587` / `STARTTLS`, validado na Etapa 0 `[6/7]`), antecipação aprovada de **Equipes/Setores (`Team` e `TeamMembership`)** (`D-01`), antecipação aprovada da documentação **OpenAPI/Swagger (`drf-spectacular`)** (`D-06`), comandos de bootstrap/validação SMTP e a camada **Frontend** (`TokenStorage` dual `localStorage`/`sessionStorage`, serviços HTTP, `auth.store.js`, `usePermissions.js` e guards no Vue Router).

---

## 2. Escopo (Inclusões e Exclusões Explícitas)

### 2.1 Inclusões da Etapa 2

- **Modelagem e Banco (`apps/accounts/`):**
  - Evolução do model `accounts.User` via nova migração (`0002_*`, preservando `0001_initial.py` intacta): `email` único case-insensitive (`USERNAME_FIELD = "email"`, usado exclusivamente para login e recuperação de senha), `username` obrigatório e único case-insensitive (`REQUIRED_FIELDS = ["username"]`, identificador principal de reconhecimento dentro do sistema), `role` (`ADMIN`, `AGENT`), `display_name` (opcional complementar), `availability` (`ONLINE`, `BUSY`, `OFFLINE`), `signature`, `ui_settings` e `updated_at`.
  - `UserManager` customizado compatível com `createsuperuser` (`role=ADMIN`) e com chamadas `create_user(username=..., password=...)` existentes na suíte da Etapa 1.
  - Model singleton `AuthSecuritySettings` (`expire_session_on_tab_close`, `session_inactivity_timeout_minutes` >= 5).
  - Model `PasswordResetCode` (armazenando apenas `code_hash`, `expires_at`, `used_at`, `invalidated_at`, `attempts`, `max_attempts`).
  - Models antecipados `Team` e `TeamMembership` (`D-01`) + registro no Django Admin.
- **Fundação de Erros (`apps/core/`):**
  - Extensão de `apps/core/exceptions.py` (`NotFoundDomainError`, `AuthenticationDomainError`) e `apps/core/exception_handler.py` configurado no DRF para traduzir exceções de domínio em respostas JSON padronizadas (`{code, message, details}`).
- **Autenticação, Sessão Ociosa, Serviços POO e Assíncronos (`apps/accounts/`):**
  - `SessionAwareJWTAuthentication` + `SessionActivityService` (sliding TTL no Redis por `sid`, encerrando sessões ociosas com HTTP `401` `session_inactivity_expired`).
  - `AuthService`, `SecuritySettingsService`, `PasswordResetService`, `AgentManagementService`, `ProfileService`, `AvailabilityService` e `TeamManagementService` herdando de `BaseService` nas mutações.
  - Task Celery `send_password_reset_code_email_task` disparada somente após commit (`register_post_commit`) para envio do código via SMTP Zimbra.
- **Permissões e API REST (`apps/accounts/` e `config/`):**
  - Permissions DRF: `IsAdminUserRole`, `IsAgentOrAdmin`, `IsSelfOrAdmin`.
  - Endpoints `/api/v1/auth/*` (login, refresh, logout, settings, password-reset, password-reset/verify, password-reset/confirm), `/api/v1/profile/*` (perfil, availability, change-password), `/api/v1/agents/*` (CRUD administrativo estrito para `ADMIN` + activate/deactivate) e `/api/v1/teams/*` (CRUD para `ADMIN`, leitura para `AGENT` restrita às equipes em que é membro).
  - Documentação OpenAPI 3 / Swagger UI / ReDoc via `drf-spectacular` (`/api/schema/`, `/api/docs/`, `/api/redoc/`), aberta em `development` e desativada por padrão (`ENABLE_API_DOCS=false`) ou restrita a `ADMIN` em `production`.
  - Management commands: `create_initial_admin` (idempotente, sem senha hardcoded) e `test_smtp_connection` (verificação manual na VM contra SMTP Zimbra com credenciais apenas no `.env` local).
- **Frontend (`frontend/src/`):**
  - `TokenStorage.js` (suportando `localStorage` padrão e `sessionStorage` quando `expire_session_on_tab_close=true`), refinamento de `ApiClient.js`, `httpClient.js`, `AuthService.js`, `AgentService.js`, `TeamService.js`, `auth.store.js`, `usePermissions.js`, guards de rota no Vue Router e chaves `pt-BR` em `i18n/locales/pt-BR.json`.
- **Testes Automatizados (`AGENTS.md` §3.2.4):**
  - Suíte `pytest` em `backend/tests/etapa2/` e suíte `Vitest` em `frontend/src/tests/`, mantendo 100% dos testes da Etapa 1 verdes.

### 2.2 Exclusões Explícitas (Fora da Etapa 2)

| Item Excluído | Destino / Justificativa | Referência |
|---|---|---|
| Cadastro público (`signup` / `register`) | **Proibido no MVP** — apenas administradores cadastram atendentes. | [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L138 |
| OAuth/SSO externo ou multi-tenancy (`Account`/`Organization`) | **Fora do MVP** — empresa única sem multi-tenancy. | [`03-duvidas-em-aberto.md`](../../../03-duvidas-em-aberto.md) item 7 |
| `EvolutionClient`, `WhatsAppInstance` (`default_team` `PROTECT`) e webhooks | **Etapa 3** | [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L142-175 |
| Contatos, grupos (`@g.us`), `@lid`, conversas, mensagens e fluxo `PENDING_APPROVAL` | **Etapas 4 e 5** | [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L179-252 |
| Presença em tempo real via Redis/Channels (`PresenceTrackerService`, `JWTAuthMiddleware`, `InboxConsumer`, `presence.update`) | **Etapa 6** | [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L256-283 |
| Telas Vue completas de Login, Esqueci minha senha, Redefinir senha e Perfil | **Etapa 7** | [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L287-313 |
| Telas administrativas completas de Atendentes/Equipes, endpoint dedicado de listagem de atendentes para atribuição/menções e transferência com justificativa | **Etapas 8 e 9** | [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L317-344 |
| Disparo real contra SMTP Zimbra dentro da suíte automatizada (`pytest`) | `pytest` usa exclusivamente `locmem.EmailBackend`; validação real Zimbra ocorre apenas via comando manual `test_smtp_connection` na VM. | [`etapa1/DECISIONS.md`](../etapa1/DECISIONS.md) §3.2 |

---

## 3. Requisitos Funcionais (`RF-01`..`RF-11`)

### `RF-01` — Modelagem de Usuário (`User`) e `UserManager`
- **Rastreabilidade:** [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L117; [`etapa0/DECISIONS.md`](../etapa0/DECISIONS.md) `D-03`, `D-06`.
- **Descrição:**
  - Evoluir `apps.accounts.models.User(AbstractUser)` preservando `db_table = "accounts_user"` e `0001_initial.py`.
  - `email`: obrigatório no cadastro REST/admin, único case-insensitive (`uq_accounts_user_email_ci`), `USERNAME_FIELD = "email"`, usado **exclusivamente para login e recuperação de senha**.
  - `username`: obrigatório no cadastro REST/admin e bootstrap, único case-insensitive (`uq_accounts_user_username_ci`), `REQUIRED_FIELDS = ["username"]`, usado como **identificador principal de reconhecimento do usuário dentro do sistema**.
  - Demais campos: `role` (`ADMIN`, `AGENT`, padrão `AGENT`), `display_name` (opcional complementar), `availability` (`ONLINE`, `BUSY`, `OFFLINE`, padrão `OFFLINE`), `signature`, `ui_settings` (`JSONField`, padrão `{}`), `updated_at`.
  - `UserManager` garantindo criação de superusuário com `role=ADMIN` e preservando compatibilidade com `User.objects.create_user(username=..., password=...)` usado nos testes da Etapa 1.

### `RF-02` — Autenticação JWT (`login`, `refresh`, `logout`)
- **Rastreabilidade:** [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L118, L120, L125, L131, L138; [`03-duvidas-em-aberto.md`](../../../03-duvidas-em-aberto.md) item 8.
- **Descrição:**
  - `POST /api/v1/auth/login/`: autentica por `email` + `password` de usuário ativo e retorna `{access, refresh, user, session_policy}`. Usuário inativo (`is_active=False`) ou credenciais inválidas devem falhar com HTTP `401`.
  - `POST /api/v1/auth/refresh/`: renova tokens com rotação (`ROTATE_REFRESH_TOKENS=True`) e blacklist do token anterior (`BLACKLIST_AFTER_ROTATION=True`), validando também se a sessão `sid` ainda está ativa no Redis; tokens inválidos/expirados/revogados/ociosos falham com HTTP `401`.
  - `POST /api/v1/auth/logout/`: requer autenticação JWT, coloca o `refresh` token na blacklist e revoga imediatamente o `sid` no Redis.
  - Nenhum endpoint público de cadastro (`signup`/`register`) pode ser exposto.

### `RF-03` — Expiração de Sessão por Inatividade (Redis) e Configurações de Sessão (`AuthSecuritySettings`)
- **Rastreabilidade:** Respostas do usuário no Gate (itens 2 e 5).
- **Descrição:**
  - `JWT_ACCESS_TOKEN_MINUTES=30` e `JWT_REFRESH_TOKEN_DAYS=7` controlam apenas a validade criptográfica dos tokens; para garantir **expiração por inatividade**, cada login gera um `sid` (Session ID) embutido nas claims de `access` e `refresh` e registra `auth:session:active:{sid}` no Redis com TTL = `session_inactivity_timeout_minutes * 60` (janela deslizante / *sliding window*).
  - Toda requisição autenticada (via `SessionAwareJWTAuthentication`) e todo `/refresh/` válido renovam o TTL da chave `sid` no Redis. Se a chave expirar por ociosidade, a requisição e o refresh são rejeitados com HTTP `401` (`code: "session_inactivity_expired"`).
  - Logout, desativação do usuário, troca de senha e confirmação de reset de senha revogam imediatamente todas as sessões ativas do usuário no Redis.
  - Model singleton `AuthSecuritySettings` + `GET/PATCH /api/v1/auth/settings/` (restrito a `IsAdminUserRole`):
    - `expire_session_on_tab_close` (`bool`, padrão `false`): retornada em `session_policy` no `/login/` para instruir o frontend a usar `sessionStorage` (`true`) ou `localStorage` (`false`).
    - `session_inactivity_timeout_minutes` (`int`, mínimo `5`, padrão configurável via `.env`).

### `RF-04` — Recuperação de Senha por Código via SMTP Zimbra
- **Rastreabilidade:** [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L118, L120, L126, L133; [`03-duvidas-em-aberto.md`](../../../03-duvidas-em-aberto.md) L64-65; [`etapa0/REPORT.md`](../etapa0/REPORT.md) §3 `[6/7]`; resposta do usuário no Gate (item 3).
- **Descrição:**
  - `POST /api/v1/auth/password-reset/` (`AllowAny`): recebe `email`, retorna sempre resposta genérica `200 OK` (anti-enumeração de contas, tanto para e-mail existente ativo quanto inexistente/inativo).
  - Para usuário ativo existente (respeitando cooldown entre reenvios), gera código de verificação criptograficamente seguro (`secrets`), persiste apenas `code_hash` em `PasswordResetCode` com `expires_at` e `max_attempts`, invalida códigos anteriores em aberto e agenda `send_password_reset_code_email_task` pós-commit (`register_post_commit`) usando as configurações SMTP Zimbra do `.env`.
  - `POST /api/v1/auth/password-reset/verify/` (`AllowAny`): valida `email` + `code` antes da troca de senha (não consome `used_at`, incrementa `attempts` em código errado e invalida ao atingir `max_attempts`).
  - `POST /api/v1/auth/password-reset/confirm/` (`AllowAny`): valida `email` + `code` + `new_password` (com validadores de senha do Django), atualiza a senha, marca `used_at` (uso único) e revoga todos os refresh tokens e sessões Redis do usuário.

### `RF-05` — Perfil Próprio, Disponibilidade e Troca de Senha
- **Rastreabilidade:** [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L118, L120, L125, L131; [`03-duvidas-em-aberto.md`](../../../03-duvidas-em-aberto.md) item 10 e L157-158.
- **Descrição:**
  - `GET /api/v1/profile/` e `PATCH /api/v1/profile/`: retornam/atualizam apenas campos próprios permitidos (`display_name`, `first_name`, `last_name`, `signature`, `ui_settings`, `availability`). Tentativa de alterar `role`, `is_active`, `email` ou `username` via `/profile/` é ignorada/rejeitada.
  - `PATCH /api/v1/profile/availability/`: atualiza `availability` (`ONLINE`, `BUSY`, `OFFLINE`) via `AvailabilityService`.
  - `POST /api/v1/profile/change-password/`: valida senha atual, aplica validadores de nova senha, atualiza senha e revoga refresh tokens e sessões anteriores.

### `RF-06` — Gestão Administrativa de Atendentes (`AgentViewSet`)
- **Rastreabilidade:** [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L118, L120, L125, L128, L132, L134, L138; resposta do usuário no Gate (item 4a).
- **Descrição:**
  - `/api/v1/agents/` gerenciado por `AgentManagementService`: criação com `email`, `username` e senha inicial definida pelo Admin, edição de dados/papel (`ADMIN`/`AGENT`), ativação (`POST /activate/`) e desativação lógica (`POST /deactivate/` e `DELETE /api/v1/agents/{id}/`).
  - **Permissão estrita (4a):** `IsAdminUserRole` em **todos** os métodos de `/api/v1/agents/` (inclusive `GET`). Usuários `AGENT` recebem `403 Forbidden`.
  - **Regra de salvaguarda:** impedir com bloqueio transacional (`select_for_update`) que o último `ADMIN` ativo do sistema seja desativado ou rebaixado para `AGENT`.
  - Ao desativar um usuário (`is_active=False`), revogar imediatamente seus refresh tokens e sessões Redis.

### `RF-07` — Matriz de Permissões DRF e Handler Global de Exceções de Domínio
- **Rastreabilidade:** [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L119, L128, L132; [`etapa1/DECISIONS.md`](../etapa1/DECISIONS.md) §3.2 (`DomainError`).
- **Descrição:**
  - Implementar em `apps/accounts/permissions.py`: `IsAdminUserRole`, `IsAgentOrAdmin`, `IsSelfOrAdmin`.
  - Implementar `apps/core/exception_handler.py` registrado em `REST_FRAMEWORK["EXCEPTION_HANDLER"]`, convertendo `DomainError` e subclasses no payload JSON `{"code": ..., "message": ..., "details": ...}` com os respectivos códigos HTTP (`400`, `401`, `403`, `404`).

### `RF-08` — Equipes / Setores Antecipados (`Team` e `TeamMembership`)
- **Rastreabilidade:** [`etapa0/DECISIONS.md`](../etapa0/DECISIONS.md) `D-01`; [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L324-329; resposta do usuário no Gate (item 4b).
- **Descrição:**
  - Models `Team` (`name` único case-insensitive, `description`, `is_active`, timestamps) e `TeamMembership` (`team`, `user`, unicidade `(team, user)`).
  - `TeamManagementService` e `TeamViewSet` (`/api/v1/teams/` e `/api/v1/teams/{id}/members/`):
    - `ADMIN`: CRUD completo e visualização de todas as equipes.
    - `AGENT` **(4b)**: `GET` restrito apenas às equipes em que é membro (`memberships__user=request.user`) e `403 Forbidden` em toda operação de escrita (`POST`, `PUT`, `PATCH`, `DELETE`, `/members/`).

### `RF-09` — Documentação OpenAPI / Swagger (`drf-spectacular`)
- **Rastreabilidade:** [`etapa0/DECISIONS.md`](../etapa0/DECISIONS.md) `D-06`; [`etapa1/REPORT.md`](../etapa1/REPORT.md) §5; resposta do usuário no Gate (item 4c).
- **Descrição:**
  - Configurar `drf-spectacular` com `SessionAwareJWTAuthenticationScheme` para schema OpenAPI 3 (`/api/schema/`, `/api/docs/`, `/api/redoc/`).
  - **Controle de acesso (4c):** aberto em `development` (`DEBUG=True` e `ENABLE_API_DOCS=True`); em `production`, desativado por padrão (`ENABLE_API_DOCS=false`) e, quando ativado, restrito a `IsAdminUserRole`.

### `RF-10` — Bootstrap do Primeiro Administrador e Validação Manual SMTP Zimbra
- **Rastreabilidade:** [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L127; resposta do usuário no Gate (item 6).
- **Descrição:**
  - `python manage.py create_initial_admin`: idempotente, aceita flags CLI (`--email`, `--username`, `--password`, `--display-name`, `--reset-password`) ou env vars (`INITIAL_ADMIN_EMAIL`, `INITIAL_ADMIN_USERNAME`, `INITIAL_ADMIN_PASSWORD`, `INITIAL_ADMIN_DISPLAY_NAME`), sem senha hardcoded.
  - `python manage.py createsuperuser` criando usuário com `role=ADMIN` e `is_active=True`.
  - `python manage.py test_smtp_connection` (`--to <email>`, `--check-only`): comando manual para validar conectividade/envio real contra o SMTP Zimbra na VM usando credenciais exclusivamente no `.env` local (fora da suíte `pytest` padrão).

### `RF-11` — Camada Frontend (`TokenStorage`, Serviços HTTP, `auth.store.js`, `usePermissions.js` e Guards)
- **Rastreabilidade:** [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L121-122; [`docs/analise/frontend.md`](../../../analise/frontend.md) §3.2; resposta do usuário no Gate (item 5).
- **Descrição:**
  - Criar `TokenStorage.js` encapsulando acesso aos tokens em `localStorage` (padrão) e `sessionStorage` (quando `expire_session_on_tab_close=true` recebido no login), limpando o storage oposto ao alternar e preservando o modo atual durante refresh.
  - Refinar `ApiClient.js` (excluindo `/v1/auth/login/`, `/v1/auth/refresh/`, `/v1/auth/password-reset/`, `/v1/auth/password-reset/verify/`, `/v1/auth/password-reset/confirm/` do refresh automático e tratando `code === "session_inactivity_expired"`).
  - Criar `httpClient.js`, `AuthService.js`, `AgentService.js`, `TeamService.js`, `auth.store.js`, `usePermissions.js` e guards no Vue Router (`requiresAuth`, `guestOnly`, `roles`). Sem telas visuais completas nesta etapa (Etapas 7 e 8).

---

## 4. Requisitos Não Funcionais (`RNF-01`..`RNF-06`)

| ID | Requisito | Descrição Verificável | Fonte |
|---|---|---|---|
| **`RNF-01`** | **Segurança, Hash de OTP e Anti-Enumeração** | Senhas com hash Django; `PasswordResetCode` persiste apenas `code_hash`; códigos/tokens/senhas nunca logados em claro; `/password-reset/` sem enumeração; zero credenciais hardcoded. | [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L103, L138 |
| **`RNF-02`** | **Atomicidade e Pós-Commit** | Toda mutação em services usa `BaseService` (`transaction.atomic()`); e-mails SMTP e efeitos colaterais rodam apenas via `register_post_commit`. | [`etapa1/DECISIONS.md`](../etapa1/DECISIONS.md) §3.2 |
| **`RNF-03`** | **Regressão Zero na Etapa 1** | Os 17 testes `pytest` e 10 testes `Vitest` da Etapa 1 continuam 100% verdes; `/api/health/` permanece público; `0001_initial.py` não é reescrita. | [`etapa1/REPORT.md`](../etapa1/REPORT.md) §4 |
| **`RNF-04`** | **Padronização de Contratos** | Enums persistidos/serializados em `UPPERCASE` (`ADMIN`, `AGENT`, `ONLINE`, `BUSY`, `OFFLINE`) (`D-06`); erros no formato `{code, message, details}` compatível com `ApiClient._toApiError()`. | [`etapa0/DECISIONS.md`](../etapa0/DECISIONS.md) `D-06` |
| **`RNF-05`** | **DAG Sem Ciclos** | `apps/accounts` depende exclusivamente de `apps/core` e bibliotecas padrão/DRF, preservando `core` ← `accounts`. | [`etapa0/DECISIONS.md`](../etapa0/DECISIONS.md) `D-02` |
| **`RNF-06`** | **Suíte Offline e Determinística** | Testes `pytest` rodam com `locmem.EmailBackend` e `CELERY_TASK_ALWAYS_EAGER=True`, sem depender de servidor SMTP externo. | [`etapa1/DECISIONS.md`](../etapa1/DECISIONS.md) §3.2 |

---

## 5. Interfaces e Contratos Esperados

### 5.1 Endpoints REST (`backend/`)

| Método | Rota | Permissão | Finalidade |
|---|---|---|---|
| `POST` | `/api/v1/auth/login/` | `AllowAny` | Autentica por `email` + `password`, cria sessão Redis (`sid`) e retorna `{access, refresh, user, session_policy}`. |
| `POST` | `/api/v1/auth/refresh/` | `AllowAny` | Valida `sid` no Redis, renova TTL de inatividade e rotaciona tokens. |
| `POST` | `/api/v1/auth/logout/` | `IsAuthenticated` | Coloca `refresh` na blacklist e revoga `sid` no Redis. |
| `GET`, `PATCH` | `/api/v1/auth/settings/` | `IsAdminUserRole` | Consulta/altera `expire_session_on_tab_close` e `session_inactivity_timeout_minutes`. |
| `POST` | `/api/v1/auth/password-reset/` | `AllowAny` | Envia código de verificação por e-mail (resposta genérica `200`). |
| `POST` | `/api/v1/auth/password-reset/verify/` | `AllowAny` | Valida `email` + `code` antes da redefinição. |
| `POST` | `/api/v1/auth/password-reset/confirm/` | `AllowAny` | Confirma `email` + `code` + `new_password`, invalida código e revoga sessões/tokens. |
| `GET`, `PATCH` | `/api/v1/profile/` | `IsAgentOrAdmin` | Consulta e atualiza perfil próprio (`username` apenas leitura). |
| `PATCH` | `/api/v1/profile/availability/` | `IsAgentOrAdmin` | Atualiza disponibilidade (`ONLINE`, `BUSY`, `OFFLINE`). |
| `POST` | `/api/v1/profile/change-password/` | `IsAgentOrAdmin` | Altera senha do usuário autenticado e revoga sessões anteriores. |
| `GET`, `POST`, `PATCH`, `DELETE` | `/api/v1/agents/` e `/{id}/` | `IsAdminUserRole` | Gestão administrativa estrita de atendentes (`AGENT` recebe `403` em tudo). |
| `POST` | `/api/v1/agents/{id}/activate/` e `/deactivate/` | `IsAdminUserRole` | Ativação/desativação administrativa com proteção ao último admin. |
| `GET` | `/api/v1/teams/` e `/{id}/` | `IsAgentOrAdmin` | `ADMIN` vê todas; `AGENT` vê apenas equipes das quais é membro. |
| `POST`, `PATCH`, `PUT`, `DELETE` | `/api/v1/teams/` e `/{id}/` | `IsAdminUserRole` | Criação/edição/remoção de equipes (`AGENT` recebe `403`). |
| `POST`, `DELETE` | `/api/v1/teams/{id}/members/` e `/{user_id}/` | `IsAdminUserRole` | Vincula/desvincula usuários em equipes. |
| `GET` | `/api/schema/`, `/api/docs/`, `/api/redoc/` | `AllowAny` (dev) / `IsAdminUserRole` ou desativado (prod) | Schema OpenAPI 3, Swagger UI e ReDoc (`D-06`). |

### 5.2 Envelope de Erro de Domínio
```json
{
  "code": "session_inactivity_expired",
  "message": "Sessão encerrada por inatividade. Faça login novamente.",
  "details": {}
}
```

### 5.3 Variáveis Aditivas em `.env.example`
- `JWT_ACCESS_TOKEN_MINUTES=30`
- `JWT_REFRESH_TOKEN_DAYS=7`
- `SESSION_INACTIVITY_TIMEOUT_MINUTES=60`
- `EXPIRE_SESSION_ON_TAB_CLOSE=false`
- `PASSWORD_RESET_CODE_LENGTH=6`
- `PASSWORD_RESET_CODE_TTL_MINUTES=15`
- `PASSWORD_RESET_MAX_ATTEMPTS=5`
- `PASSWORD_RESET_RESEND_COOLDOWN_SECONDS=60`
- `ENABLE_API_DOCS=true`

---

## 6. Critérios de Aceite Verificáveis

1. `docker compose ps` mantém os 6 serviços (`db`, `redis`, `backend`, `celery_worker`, `celery_beat`, `frontend`) com status `healthy`.
2. `python manage.py check` e `python manage.py makemigrations --check --dry-run` passam sem erros nem migrações pendentes.
3. Login ocorre por `email` + `password`; dentro da API/store o usuário é identificado por `username`; usuário inativo recebe `401`; nenhum endpoint de `signup` existe.
4. Expiração por inatividade no Redis encerra sessão ociosa após `session_inactivity_timeout_minutes` tanto para `access` quanto para `refresh` (`401` `session_inactivity_expired`).
5. Fluxo de recuperação por código envia e-mail em `locmem.EmailBackend` no `pytest`, valida código em `/verify/`, limita tentativas inválidas, garante uso único em `/confirm/` e revoga sessões/tokens.
6. RBAC: `AGENT` recebe `403` em todo `/api/v1/agents/` (inclusive `GET`), vê apenas suas equipes em `GET /api/v1/teams/`, recebe `403` em escrita de equipes e `ADMIN` não pode desativar/rebaixar o último `ADMIN` ativo.
7. `GET /api/schema/` e `GET /api/docs/` respondem HTTP `200` em dev/test e respeitam `ENABLE_API_DOCS` + `IsAdminUserRole` em produção.
8. `TokenStorage` suporta `localStorage` (padrão) e `sessionStorage` conforme `expire_session_on_tab_close` no login.
9. Suítes `pytest` (Etapa 1 + Etapa 2) e `Vitest` (Etapa 1 + Etapa 2) passam **100%**, `npm run build` conclui sem erros e `python3 scripts/update_maps.py --check` retorna exit code `0`.

---

## 7. Lacunas e Informações Faltantes (Status Pós-Respostas do Gate)

### 7.1 Decisões Já Confirmadas pelo Usuário
- **Item 1:** Login por `email` (exclusivo para entrada e recuperação de senha) e reconhecimento interno por `username`.
- **Item 2:** `JWT_ACCESS_TOKEN_MINUTES=30` e `JWT_REFRESH_TOKEN_DAYS=7` confirmados, complementados por controle de expiração por inatividade no Redis (`SessionActivityService`) e configuração pelo Admin (`AuthSecuritySettings`).
- **Item 3:** Recuperação de senha por código de verificação enviado via e-mail (SMTP Zimbra) com validação na plataforma antes de redefinir.
- **Item 4:** `4a` `AGENT` recebe `403` em todo `/api/v1/agents/` (inclusive `GET`); `4b` `AGENT` faz `GET` apenas nas equipes em que é membro (`403` em escrita); `4c` OpenAPI aberto em dev e restrito a `ADMIN` ou desativado via `ENABLE_API_DOCS=false` em produção.
- **Item 5:** Escopo frontend sem telas visuais na Etapa 2; tokens encapsulados na classe `TokenStorage` suportando `localStorage` (padrão) e `sessionStorage` conforme `expire_session_on_tab_close` configurado pelo Admin.
- **Item 6:** `create_initial_admin` idempotente sem senha hardcoded + validação SMTP Zimbra com `locmem` no `pytest` e comando manual `test_smtp_connection` na VM usando `.env` local.

### 7.2 Confirmações Finais (Aprovadas pelo Usuário)
1. **Tempo padrão de inatividade (`SESSION_INACTIVITY_TIMEOUT_MINUTES`):** **`60` minutos** (mínimo `5` minutos, configurável via `.env` e editável pelo Admin em `GET/PATCH /api/v1/auth/settings/`) — **Confirmado**.
2. **Parâmetros do código de recuperação de senha por e-mail:** código numérico de **`6` dígitos** (`PASSWORD_RESET_CODE_LENGTH=6`), validade de **`15` minutos** (`PASSWORD_RESET_CODE_TTL_MINUTES=15`), máximo de **`5` tentativas** inválidas (`PASSWORD_RESET_MAX_ATTEMPTS=5`) e cooldown de **`60` segundos** entre reenvios (`PASSWORD_RESET_RESEND_COOLDOWN_SECONDS=60`) — **Confirmado**.
