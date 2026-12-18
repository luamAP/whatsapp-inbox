# Mapa Secundário — `backend/apps/accounts/`

Voltar ao mapa pai: [`../MAP.md`](../MAP.md)

> Mapa criado automaticamente por `scripts/update_maps.py`. Descrições manuais existentes devem ser preservadas nas próximas execuções.

---

## Estrutura de `backend/apps/accounts/`

| Caminho | Tipo | Descrição |
|---|---|---|
| [`__init__.py`](__init__.py) | Arquivo | Inicialização do pacote `apps.accounts`. |
| [`apps.py`](apps.py) | Arquivo | `AccountsConfig` com `ready()` registrando `apps.accounts.schema`. |
| [`migrations/`](migrations/) | Pasta | Migrações Django (`0001_initial.py` e `0002_user_profile_security_reset_and_teams.py`). |
| [`models.py`](models.py) | Arquivo | `User` (`USERNAME_FIELD="email"`), `UserManager`, `AuthSecuritySettings`, `PasswordResetCode`, `Team` e `TeamMembership`. |
| [`admin.py`](admin.py) | Arquivo | Registro no Django Admin de `User`, `AuthSecuritySettings`, `PasswordResetCode`, `Team` e `TeamMembership`. |
| [`authentication.py`](authentication.py) | Arquivo | `SessionAwareJWTAuthentication` validando janela deslizante de inatividade no Redis (`sid`). |
| [`management/`](management/MAP.md) | Pasta | Management commands (`create_initial_admin` e `test_smtp_connection`). |
| [`permissions.py`](permissions.py) | Arquivo | Permissões DRF: `IsAdminUserRole`, `IsAgentOrAdmin` e `IsSelfOrAdmin`. |
| [`schema.py`](schema.py) | Arquivo | `SessionAwareJWTAuthenticationScheme(OpenApiAuthenticationExtension)` para `drf-spectacular`. |
| [`serializers.py`](serializers.py) | Arquivo | Serializers de auth, settings de segurança, reset OTP, perfil, atendentes e equipes. |
| [`services/`](services/MAP.md) | Pasta | Camada de serviços POO de `accounts`. |
| [`tasks.py`](tasks.py) | Arquivo | Task Celery `send_password_reset_code_email_task` (envio via SMTP sem logar OTP). |
| [`urls.py`](urls.py) | Arquivo | Roteamento REST `/api/v1/auth/*`, `/api/v1/profile/*`, `/api/v1/agents/*` e `/api/v1/teams/*`. |
| [`views.py`](views.py) | Arquivo | `AuthViewSet`, `AuthSecuritySettingsView`, `ProfileView`, `AgentViewSet` e `TeamViewSet`. |
