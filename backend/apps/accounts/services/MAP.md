# Mapa Secundário — `backend/apps/accounts/services/`

Voltar ao mapa pai: [`../MAP.md`](../MAP.md)

> Mapa criado automaticamente por `scripts/update_maps.py`. Descrições manuais existentes devem ser preservadas nas próximas execuções.

---

## Estrutura de `backend/apps/accounts/services/`

| Caminho | Tipo | Descrição |
|---|---|---|
| [`__init__.py`](__init__.py) | Arquivo | Exporta todos os services públicos de `accounts`. |
| [`agent_service.py`](agent_service.py) | Arquivo | `AgentManagementService` (CRUD de atendentes e proteção transacional ao último `ADMIN` ativo). |
| [`auth_service.py`](auth_service.py) | Arquivo | `AuthService` (JWT + `sid`) e `PasswordResetService` (OTP hashed, cooldown e revogação). |
| [`profile_service.py`](profile_service.py) | Arquivo | `ProfileService` (perfil próprio e troca de senha) e `AvailabilityService`. |
| [`session_service.py`](session_service.py) | Arquivo | `SessionActivityService` (sliding TTL no Redis) e `SecuritySettingsService`. |
| [`team_service.py`](team_service.py) | Arquivo | `TeamManagementService` (CRUD de equipes e vínculo de membros). |
