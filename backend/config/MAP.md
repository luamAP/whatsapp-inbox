# Mapa Secundário — `backend/config/`

Voltar ao mapa pai: [`../MAP.md`](../MAP.md)

---

## Estrutura de `backend/config/`

| Caminho | Tipo | Descrição |
|---|---|---|
| [`__init__.py`](__init__.py) | Arquivo | Exporta `celery_app` na inicialização do projeto Django. |
| [`asgi.py`](asgi.py) | Arquivo | Roteador ASGI (`ProtocolTypeRouter`) servido via `uvicorn[standard]`. |
| [`celery.py`](celery.py) | Arquivo | Instância Celery `whatsapp_inbox` com autodiscover de tasks. |
| [`urls.py`](urls.py) | Arquivo | Roteamento raiz (`admin/` e `api/health/` -> `HealthCheckView`). |
| `settings/` | Pasta | Split de configurações: `__init__.py`, `base.py`, `development.py`, `production.py` e `test.py`. |
