# `whatsapp-inbox`

Sistema de caixa de entrada multi-atendente e multi-instância para WhatsApp integrado à **Evolution API v2.3.7**, projetado para substituir o Chatwoot com suporte a ~20 atendentes simultâneos, equipes/setores, grupos (`@g.us`), `@lid`, mídia local em streaming até `180 MB` (retenção de `100 dias`), relatórios 24/7 (CSV/Excel/PDF), modo escuro obrigatório e interface `pt-BR` preparada para `i18n`.

---

## Stack Tecnológica (Verificada na Etapa 1)

- **Backend:** Python `3.12`, Django `5.1`, Django REST Framework, Django Channels, Uvicorn (ASGI), Celery (`worker` + `beat`), PostgreSQL `16` (dedicado), Redis `7` (dedicado), `pytest`.
- **Frontend:** Vue `3`, Vite `5`, Pinia, Vue Router, Tailwind CSS `3` (`darkMode: "class"`), `vue-i18n` (`pt-BR`), Axios (`ApiClient` com refresh *single-flight*), `Vitest`.
- **Infraestrutura & Governança:** Docker Compose (`6` serviços com `restart: unless-stopped`, `healthcheck` e rotação de logs), rede Docker externa `evolutionapi_default`, [`scripts/preflight_vm.sh`](scripts/preflight_vm.sh) e [`scripts/update_maps.py`](scripts/update_maps.py).

---

## Estrutura do Repositório

Consulte [`MAP.md`](MAP.md) para a navegação completa por mapas secundários:

- [`AGENTS.md`](AGENTS.md) — Regras obrigatórias de governança por etapa, política zero-suposições e manutenção dos mapas.
- [`MAP.md`](MAP.md) — Mapa principal da raiz do repositório.
- [`docs/MAP.md`](docs/MAP.md) — Documentação de análise, proposta das 13 etapas, dúvidas consolidadas, fluxo de implementação e relatórios em `docs/versions/`.
- [`docs/04-fluxo-implementacao.md`](docs/04-fluxo-implementacao.md) — Fluxo visual completo (Mermaid) de cada etapa, do planejamento à validação manual.
- [`backend/`](backend/MAP.md) — Projeto Django (`core`, `accounts`, `contacts`, `conversations`, `whatsapp`, `realtime`, `reports`) e suíte `pytest`.
- [`frontend/`](frontend/MAP.md) — Aplicação SPA Vue 3 + Vite + Tailwind + `Vitest`.
- `scripts/` — Utilitários operacionais (`preflight_vm.sh` e `update_maps.py`).
- [`tests/`](tests/MAP.md) — Suítes de testes da Etapa 0 e dos scripts do repositório.
- [`referencias/`](referencias/MAP.md) — Códigos de referência de terceiros (**somente leitura**, ignorados no Git).

---

## Como Subir o Ambiente Local (Etapa 1)

1. Copie o template de variáveis de ambiente para `.env` (ignorado pelo Git) e ajuste as credenciais locais:
   ```bash
   cp .env.example .env
   ```
2. Confirme a existência da rede Docker externa `evolutionapi_default` (na VM já existe com a Evolution API; em ambiente isolado fora da VM, crie-a com `docker network create evolutionapi_default`):
   ```bash
   docker network ls | grep evolutionapi_default
   ```
3. Suba os 6 serviços (`db`, `redis`, `backend`, `celery_worker`, `celery_beat`, `frontend`) e verifique os healthchecks:
   ```bash
   docker compose up -d --build
   docker compose ps
   ```
4. Endpoints locais padrão:
   - **Frontend (Vite):** `http://localhost:5173`
   - **Backend Healthcheck:** `http://localhost:8073/api/health/`
   - *Nota:* `db` e `redis` permanecem isolados apenas na rede interna `inbox_internal` (sem bind nas portas `5432`/`6379` do host).

---

## Comandos Úteis (Testes, Mapas e Pré-voo)

```bash
# Backend (Django + pytest)
docker compose exec -T backend python manage.py check
docker compose exec -T backend python manage.py makemigrations --check --dry-run
docker compose exec -T backend pytest -v

# Frontend (Vitest + build de produção)
docker compose exec -T frontend npm test -- --run
docker compose exec -T frontend npm run build

# Mapas do repositório (MAP.md)
python3 scripts/update_maps.py --check
python3 scripts/update_maps.py --write

# Testes dos scripts do repositório
python3 -m unittest discover -s tests/scripts -v
python3 -m unittest discover -s tests/etapa0 -v

# Pré-voo operacional somente leitura na VM
./scripts/preflight_vm.sh --help
```

---

## Status Atual do Roadmap (`v1`)

| Etapa | Escopo Principal | Status | Referência |
|---|---|---|---|
| **Etapa 0** | Pré-voo na VM, baseline Git/`.gitignore` e decisões pré-Etapa 1 | Concluída | [`docs/versions/v1/etapa0/REPORT.md`](docs/versions/v1/etapa0/REPORT.md) |
| **Etapa 1** | Infraestrutura Docker (6 serviços), base Django + Vue 3 e suítes iniciais | Concluída | [`docs/versions/v1/etapa1/REPORT.md`](docs/versions/v1/etapa1/REPORT.md) |
| **Etapas 2 a 13** | Auth JWT/Equipes, Evolution API, Inbox, Channels, Mídia 180 MB, Relatórios, Grupos e Deploy | Planejadas | [`docs/02-proposta-etapas.md`](docs/02-proposta-etapas.md) |

---

## Governança e Fluxo de Desenvolvimento

O projeto segue rigorosamente [`AGENTS.md`](AGENTS.md): nenhuma etapa começa a ser codificada sem [`SPEC.md`](docs/04-fluxo-implementacao.md) e `DECISIONS.md` aprovados pelo usuário (regra zero-suposições), a codificação roda sempre em paralelo a um subagente/worker de testes com posse disjunta de arquivos, e os mapas são validados com `python3 scripts/update_maps.py --check` antes do `REPORT.md`. Veja o fluxo completo e os diagramas em [`docs/04-fluxo-implementacao.md`](docs/04-fluxo-implementacao.md).
