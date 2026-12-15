# Mapa Principal do Repositório (`whatsapp-inbox`)

> **Leitura obrigatória:** todo agente deve ler este mapa antes de explorar arquivos ou iniciar qualquer implementação (regra definida em [`AGENTS.md`](AGENTS.md)). Atualize este arquivo e os mapas secundários afetados ao final de cada etapa.

---

## Estrutura Atual da Raiz (`/home/luan/whatsapp-inbox/`)

| Caminho | Tipo | Descrição |
|---|---|---|
| [`AGENTS.md`](AGENTS.md) | Arquivo | Regras obrigatórias do projeto (ciclo por etapa, subagente paralelo de testes, política zero-suposições e manutenção dos mapas). |
| [`.env.example`](.env.example) | Arquivo | Template completo de variáveis de ambiente sem segredos reais (`BACKEND_PORT=8073`, `FRONTEND_PORT=5173`, SMTP Zimbra, Evolution API). |
| [`.gitignore`](.gitignore) | Arquivo | Regras de ignore para segredos (`.env`, `*.pem`, `*.key`), caches Python/Node, temporários de SO/editor e pasta `referencias/`. |
| [`MAP.md`](MAP.md) | Arquivo | Este mapa principal do repositório. |
| [`backend/`](backend/MAP.md) | Pasta | Projeto Django 5.1 + DRF + Channels + Uvicorn + Celery + `pytest` → **ver [`backend/MAP.md`](backend/MAP.md)**. |
| [`docker-compose.yml`](docker-compose.yml) | Arquivo | Orquestração Docker local com 6 serviços (`db`, `redis`, `backend`, `celery_worker`, `celery_beat`, `frontend`), healthchecks e rede externa `evolutionapi_default`. |
| [`docs/`](docs/MAP.md) | Pasta | Documentação de análise, proposta de etapas, dúvidas consolidadas e `versions/v<N>/etapa<M>/` → **ver [`docs/MAP.md`](docs/MAP.md)**. |
| [`frontend/`](frontend/MAP.md) | Pasta | Projeto Vue 3 + Vite + Pinia + Vue Router + Tailwind CSS + `vue-i18n` + `Vitest` → **ver [`frontend/MAP.md`](frontend/MAP.md)**. |
| [`referencias/`](referencias/MAP.md) | Pasta | Repositórios de referência de terceiros (**somente leitura**, ignorados no Git) → **ver [`referencias/MAP.md`](referencias/MAP.md)**. |
| `scripts/` | Pasta | Utilitários operacionais do repositório (inclui [`scripts/preflight_vm.sh`](scripts/preflight_vm.sh) para pré-voo somente leitura na VM e [`scripts/update_maps.py`](scripts/update_maps.py) para verificar/atualizar os `MAP.md`). |
| [`tests/`](tests/MAP.md) | Pasta | Suítes de testes automatizados por etapa → **ver [`tests/MAP.md`](tests/MAP.md)**. |
| [`README.md`](README.md) | Arquivo | Documentação inicial do projeto (visão geral, stack, como subir o Docker Compose, comandos úteis e status do roadmap). |

---

## Índice de Mapas Secundários

| Pasta | Mapa Secundário | Conteúdo Coberto |
|---|---|---|
| `backend/` | [`backend/MAP.md`](backend/MAP.md) | Dockerfile, settings, 7 apps Django (`core`, `accounts`, etc.) e suíte `pytest`. |
| `docs/` | [`docs/MAP.md`](docs/MAP.md) | Documentos de referência, análises técnicas, plano consolidado do MVP e estrutura de versões/etapas. |
| `frontend/` | [`frontend/MAP.md`](frontend/MAP.md) | Scaffold Vue 3, Vite, Tailwind (modo escuro), `vue-i18n`, `ApiClient`, Pinia e `Vitest`. |
| `referencias/` | [`referencias/MAP.md`](referencias/MAP.md) | Visão de alto nível dos códigos de referência (`evolution-api` v2.3.8 e `chatwoot-v4.1.0`) — **somente leitura**. |
| `tests/` | [`tests/MAP.md`](tests/MAP.md) | Suítes de testes automatizados por etapa (iniciando em `tests/etapa0/`). |

---

## Estrutura Planejada (Ainda Não Criada no Repositório)

Os itens abaixo estão previstos em [`docs/02-proposta-etapas.md`](docs/02-proposta-etapas.md), mas **ainda não existem em disco**:

- `deploy/` — Artefatos de produção Docker/Nginx (previsto na Etapa 13).

---

## Regra de Expansão de Mapas

Qualquer nova pasta criada no projeto que contenha **mais de 5 arquivos** ou **subpastas com conteúdo próprio** deve receber um `MAP.md` local, referenciado no `MAP.md` do diretório pai (exceto `referencias/`, mapeada apenas em alto nível, e `.agents/`, diretório padrão de harness de IA não mapeado).
