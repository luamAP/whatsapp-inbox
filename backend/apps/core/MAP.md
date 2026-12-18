# Mapa Secundário — `backend/apps/core/`

Voltar ao mapa pai: [`../MAP.md`](../MAP.md)

> Mapa criado automaticamente por `scripts/update_maps.py`. Descrições manuais existentes devem ser preservadas nas próximas execuções.

---

## Estrutura de `backend/apps/core/`

| Caminho | Tipo | Descrição |
|---|---|---|
| [`__init__.py`](__init__.py) | Arquivo | Arquivo Python. |
| [`apps.py`](apps.py) | Arquivo | Arquivo Python. |
| [`exceptions.py`](exceptions.py) | Arquivo | Hierarquia `DomainError`, `ValidationDomainError`, `PermissionDeniedError`, `NotFoundDomainError` e `AuthenticationDomainError`. |
| [`models.py`](models.py) | Arquivo | `TimeStampedModel` abstrato com `created_at` e `updated_at`. |
| [`services.py`](services.py) | Arquivo | `BaseService` com `transaction.atomic()` e callbacks `register_post_commit`. |
| [`views.py`](views.py) | Arquivo | `HealthCheckView` pública (`GET /api/health/`). |
| [`exception_handler.py`](exception_handler.py) | Arquivo | `domain_exception_handler` traduzindo exceções de domínio para `{code, message, details}`. |
