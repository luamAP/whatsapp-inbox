# Mapa Secundário — `backend/apps/`

Voltar ao mapa pai: [`../MAP.md`](../MAP.md)

---

## Apps Django (Ordem do DAG Sem Ciclos)

| Caminho | Descrição |
|---|---|
| `__init__.py` | Pacote raiz dos apps locais. |
| [`core/`](core/MAP.md) | Fundação compartilhada: `CoreConfig` (`apps.py`), `TimeStampedModel` (`models.py`), `DomainError` / `ValidationDomainError` / `PermissionDeniedError` (`exceptions.py`), `BaseService` (`services.py`) e `HealthCheckView` (`views.py`). |
| [`accounts/`](accounts/MAP.md) | Autenticação e usuários: `AccountsConfig` (`apps.py`), `User(AbstractUser)` mínimo (`models.py`, `db_table = "accounts_user"`) e `migrations/0001_initial.py`. |
| `contacts/` | App base para gestão de contatos e grupos (scaffold inicial `apps.py`). |
| `whatsapp/` | App base para integração com Evolution API v2.3.7 (scaffold inicial `apps.py`). |
| `conversations/` | App base para conversas e mensagens (scaffold inicial `apps.py`). |
| `realtime/` | App base para WebSockets / Django Channels (scaffold inicial `apps.py`). |
| `reports/` | App base para métricas e relatórios (scaffold inicial `apps.py`). |
