# Mapa Secundário — `backend/`

Voltar ao mapa pai: [`../MAP.md`](../MAP.md)

---

## Estrutura de `backend/`

| Caminho | Tipo | Descrição |
|---|---|---|
| [`Dockerfile`](Dockerfile) | Arquivo | Imagem `python:3.12-slim` com dependências de `requirements.txt` e diretório `/app/media`. |
| [`requirements.txt`](requirements.txt) | Arquivo | Fonte única de dependências Python (Django 5.1, DRF, Channels, Uvicorn, Celery, psycopg, redis, pytest, PyYAML). |
| [`pyproject.toml`](pyproject.toml) | Arquivo | Configuração de `pytest` (`addopts = "--ds=config.settings.test"`) e `ruff`. |
| [`manage.py`](manage.py) | Arquivo | Utilitário CLI do Django (`DJANGO_SETTINGS_MODULE=config.settings.development` padrão). |
| [`config/`](config/MAP.md) | Pasta | Configurações ASGI, Celery, URLs raiz e split de settings (`base`, `development`, `production`, `test`). |
| [`apps/`](apps/MAP.md) | Pasta | 7 apps Django do domínio (`core`, `accounts`, `contacts`, `whatsapp`, `conversations`, `realtime`, `reports`). |
| [`tests/`](tests/MAP.md) | Pasta | Suíte automatizada `pytest` organizada por etapa (`tests/etapa1/`). |
