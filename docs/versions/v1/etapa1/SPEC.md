# SPEC — v1 / Etapa 1: Infraestrutura Docker, Projeto Base e Pipeline de Testes

**Versão:** `v1`  
**Etapa:** `etapa1`  
**Status:** `Rascunho (aguardando DECISIONS.md e Gate de Aprovação Humana — AGENTS.md §3.2.3)`  
**Fontes de Referência:** [`02-proposta-etapas.md`](../../../02-proposta-etapas.md), [`03-duvidas-em-aberto.md`](../../../03-duvidas-em-aberto.md), [`etapa0/DECISIONS.md`](../etapa0/DECISIONS.md) e [`etapa0/REPORT.md`](../etapa0/REPORT.md)

---

## 1. Identificação e Objetivo da Etapa 1 (`v1`)

Estruturar o repositório `/home/luan/whatsapp-inbox` com um ambiente Docker reproduzível e dimensionado para **20 atendentes simultâneos**, composto por 6 serviços (`db`, `redis`, `backend`, `celery_worker`, `celery_beat`, `frontend`), conectado à rede Docker externa confirmada na Etapa 0 (`evolutionapi_default`), com:

- **Backend Django (`backend/`):** estrutura dos 7 apps (`core`, `accounts`, `contacts`, `conversations`, `whatsapp`, `realtime`, `reports`), `AUTH_USER_MODEL = "accounts.User"` mínimo (`D-03`), `apps/core/` com `TimeStampedModel`, exceções de domínio, `BaseService` e `HealthCheckView` (`/api/health/`), servidor ASGI `uvicorn[standard]` (`D-04`) e suíte inicial `pytest`.
- **Frontend Vue 3 (`frontend/`):** projeto base Vue 3 + Vite + Pinia + Vue Router + Tailwind CSS + `vue-i18n` (`pt-BR`) + modo escuro (`darkMode: 'class'` + tokens semânticos CSS + `ui.store.js`) + `ApiClient.js` + `Vitest` (`D-05`).
- **Configuração e Resiliência:** `.env.example` completo e sem segredos reais, volume persistente para `MEDIA_ROOT`, políticas de reinício automático (`restart: unless-stopped`), `healthcheck` em todos os serviços e rotação de logs Docker.

---

## 2. Escopo (Inclusões e Exclusões Explícitas)

### 2.1 Inclusões da Etapa 1

- Arquivo `docker-compose.yml` com os serviços `db`, `redis`, `backend`, `celery_worker`, `celery_beat` e `frontend`, volumes persistentes (`postgres_data`, `redis_data`, `media_data`), rede externa `evolutionapi_default`, `restart: unless-stopped`, `healthcheck` em todos os serviços e rotação de logs.
- Arquivo `.env.example` completo, documentado e livre de segredos reais.
- Projeto base `backend/` com split de settings (`base.py`, `development.py`, `production.py`, `test.py`), configuração Celery (`celery.py`), servidor ASGI `uvicorn[standard]`, 7 apps Django registrados, `accounts.User` mínimo com migração inicial e fundação POO em `apps/core/`.
- Endpoint `GET /api/health/` verificando PostgreSQL e Redis.
- Projeto base `frontend/` com Vue 3, Vite (HMR e proxy `/api` e `/ws`), Pinia, Vue Router, Tailwind CSS (`darkMode: 'class'`), `vue-i18n` (`pt-BR`), `ui.store.js`, `ApiClient.js` e `Vitest`.
- Suítes automatizadas iniciais em `pytest` (backend) e `Vitest` (frontend).

### 2.2 Exclusões Explícitas (Fora da Etapa 1)

| Item Excluído | Etapa de Destino | Referência |
|---|---|---|
| Login JWT, refresh/logout, endpoints `/api/v1/auth/*`, recuperação de senha via SMTP Zimbra, `Team` / `TeamMembership`, `AgentViewSet`, `ProfileView` e `drf-spectacular` (OpenAPI) | **Etapa 2** | [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L108-139, [`etapa0/DECISIONS.md`](../etapa0/DECISIONS.md) `D-01`, `D-06` |
| `EvolutionClient`, model `WhatsAppInstance`, endpoints de instância, webhooks Evolution e monitoramento de conexão | **Etapa 3** | [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L142-169, `D-02`, `D-07` |
| Models e processamento de contatos, grupos (`@g.us`), `@lid`, conversas e mensagens estruturadas | **Etapa 4** | [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L57 |
| API REST da caixa de entrada, CRUD/aprovação de contatos (`PENDING_APPROVAL`) e "Nova conversa" | **Etapa 5** | [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L58 |
| WebSocket consumers (`InboxConsumer`), presença em tempo real e menções em tempo real | **Etapa 6** | [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L59, `D-06` |
| Telas completas de atendimento, chat em tempo real, alertas sonoros e notificações no navegador | **Etapa 7** | [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L60 |
| Atribuição/transferência com justificativa, notas internas, respostas rápidas, `InteractiveButtonStrategy`, streaming de mídia `180 MB` / limpeza `100 dias`, relatórios e gestão de grupos | **Etapas 8 a 12** | [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L61-65 |
| Deploy Docker/Nginx de produção (`seminf.wpp.luanlucas.site`), HTTPS, `/webhook/set/suporte_glpi` e desligamento do Chatwoot | **Etapa 13** | [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L66, [`etapa0/REPORT.md`](../etapa0/REPORT.md) §3 `[4/7]` |

---

## 3. Requisitos Funcionais (`RF-01`..`RF-07`)

### `RF-01` — Orquestração Docker Compose, Rede Externa e Healthchecks
- **Rastreabilidade:** [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L73, L89, L91, L101, L104; [`etapa0/DECISIONS.md`](../etapa0/DECISIONS.md) `D-04`; [`etapa0/REPORT.md`](../etapa0/REPORT.md) §3 `[1/7]` e `[7/7]`.
- **Descrição:**
  - `docker-compose.yml` na raiz deve definir exatamente 6 serviços: `db` (PostgreSQL), `redis` (Redis), `backend` (Django ASGI), `celery_worker`, `celery_beat` e `frontend` (Vite).
  - Todos os 6 serviços devem possuir `restart: unless-stopped` para reinício automático após queda de energia ou falhas contínuas.
  - Todos os 6 serviços devem possuir `healthcheck` funcional:
    - `db`: verificação de prontidão PostgreSQL (`pg_isready`).
    - `redis`: verificação de resposta Redis (`redis-cli ping`).
    - `backend`: verificação HTTP em `/api/health/`.
    - `celery_worker`: verificação de resposta do worker Celery (`inspect ping`).
    - `celery_beat`: verificação por PID/processo (conforme `D-04`, pois ainda não existem tasks periódicas até a Etapa 10).
    - `frontend`: verificação HTTP na porta do servidor Vite.
  - Volumes persistentes dedicados: `postgres_data`, `redis_data` e `media_data` (mapeado para `MEDIA_ROOT`).
  - Declaração da rede externa `evolutionapi_default` (`external: true`, confirmada na Etapa 0 `[1/7]`), conectada aos serviços que se comunicam com `evolution_api` (`backend`, `celery_worker`).
  - Zero colisão com portas já ocupadas na VM (`80`, `5432`, `6379`, `8080`, `3005`, `5434` observadas na Etapa 0 `[7/7]`), mantendo `db` e `redis` acessíveis apenas na rede interna Docker (sem bind em `5432`/`6379` no host).

### `RF-02` — Arquivo `.env.example` Completo e Sem Segredos Reais
- **Rastreabilidade:** [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L80, L90, L103; [`03-duvidas-em-aberto.md`](../../../03-duvidas-em-aberto.md) L13-22, L138-142, L161; [`etapa0/REPORT.md`](../etapa0/REPORT.md) §3 `[6/7]`.
- **Descrição:**
  - Deve existir `.env.example` na raiz do repositório, totalmente documentado e sem nenhuma credencial/chave real.
  - Deve contemplar:
    - Django/Segurança: `DJANGO_SETTINGS_MODULE`, `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`.
    - PostgreSQL e Redis/Celery: `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT`, `DATABASE_URL`, `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`.
    - Evolution API v2.3.7: `EVOLUTION_BASE_URL=http://evolution_api:8080` (com alternativa documentada em comentário `http://172.22.3.126:8080`), `EVOLUTION_API_KEY` (placeholder), `EVOLUTION_INSTANCE_NAME=suporte_glpi`.
    - Mídia e Flags: `MEDIA_ROOT`, `MAX_UPLOAD_SIZE_MB=180`, `MEDIA_RETENTION_DAYS=100`, `ENABLE_WHATSAPP_BUTTONS=false`.
    - SMTP Zimbra (documentado para Etapas 2 e 13, conforme evidência verificada na Etapa 0 `[6/7]`): `EMAIL_HOST=mailsmtp.manaus.am.gov.br`, `EMAIL_PORT=587`, `EMAIL_USE_TLS=true`, `EMAIL_HOST_USER` (placeholder), `EMAIL_HOST_PASSWORD` (vazio/placeholder, sem senha), `DEFAULT_FROM_EMAIL`.
    - Frontend: variáveis de integração Vite (ex.: `VITE_API_BASE_URL`, `VITE_WS_BASE_URL` ou configuração do proxy).

### `RF-03` — Backend: Split de Settings, ASGI (`uvicorn[standard]`) e Celery
- **Rastreabilidade:** [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L80; [`etapa0/DECISIONS.md`](../etapa0/DECISIONS.md) `D-04`.
- **Descrição:**
  - `backend/` deve organizar configurações em `base.py`, `development.py`, `production.py` e `test.py`.
  - Configurações sensíveis e de ambiente (`SECRET_KEY`, `DATABASE_URL`, `REDIS_URL`, `EVOLUTION_BASE_URL`, `EVOLUTION_API_KEY`, `MEDIA_ROOT`, `MAX_UPLOAD_SIZE_MB`, `MEDIA_RETENTION_DAYS`, `ENABLE_WHATSAPP_BUTTONS`, SMTP) lidas exclusivamente de variáveis de ambiente / `.env`.
  - Servidor ASGI único padronizado com `uvicorn[standard]` (`uvicorn config.asgi:application`) conforme `D-04`.
  - Módulo Celery configurado (`celery.py`) conectado ao Redis como broker e result backend para suportar `celery_worker` e `celery_beat`.

### `RF-04` — Backend: Estrutura dos 7 Apps Django e `AUTH_USER_MODEL` Mínimo
- **Rastreabilidade:** [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L92; [`etapa0/DECISIONS.md`](../etapa0/DECISIONS.md) `D-03`.
- **Descrição:**
  - Criar e registrar os 7 apps em `INSTALLED_APPS`: `core`, `accounts`, `contacts`, `conversations`, `whatsapp`, `realtime`, `reports`.
  - Definir `AUTH_USER_MODEL = "accounts.User"` antes da primeira migração do projeto (`D-03`).
  - Implementar `User(AbstractUser)` mínimo em `apps/accounts/models.py` com sua migração inicial (`0001_initial.py`), mantendo campos adicionais de domínio (`role`, `availability`, `signature`, etc.) para a Etapa 2.

### `RF-05` — Backend: Fundação POO em `apps/core/` e Endpoint `/api/health/`
- **Rastreabilidade:** [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L81-84, L97-98.
- **Descrição:**
  - `TimeStampedModel`: classe abstrata base (`abstract = True`) com `created_at` e `updated_at`.
  - Hierarquia de exceções de domínio: `DomainError`, `ValidationDomainError`, `PermissionDeniedError`.
  - `BaseService`: classe abstrata que encapsula execução em `transaction.atomic()` e agendamento de callbacks pós-commit via `transaction.on_commit`.
  - `HealthCheckView`: endpoint `GET /api/health/` que verifica ativamente a conectividade com PostgreSQL e Redis, retornando HTTP `200` quando ambos estão operacionais e HTTP `503` em caso de falha de dependência.

### `RF-06` — Frontend: Scaffold Vue 3 + Vite + Pinia + Router + Tailwind + `vue-i18n` + Modo Escuro + `ApiClient`
- **Rastreabilidade:** [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L85-86; [`03-duvidas-em-aberto.md`](../../../03-duvidas-em-aberto.md) L187-190; [`etapa0/DECISIONS.md`](../etapa0/DECISIONS.md) `D-05`.
- **Descrição:**
  - Scaffold em `frontend/` com Vue 3, Vite, Pinia, Vue Router e Tailwind CSS.
  - `vue-i18n` configurado com locale padrão `pt-BR` (`D-05`).
  - Modo escuro obrigatório (`D-05`): `darkMode: 'class'` no Tailwind, tokens semânticos CSS (claro/escuro) e store `ui.store.js` para alternância e persistência do tema.
  - `ApiClient.js` base contendo suporte a interceptors JWT, fluxo de refresh *single-flight* e método `postMultipart` com progresso de upload.
  - Container `frontend` executando Vite com HMR habilitado e proxy para `/api` e `/ws` direcionado ao `backend`.

### `RF-07` — Suítes Automatizadas Iniciais (`pytest` e `Vitest`)
- **Rastreabilidade:** [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L93, L95-98, L102; [`etapa0/DECISIONS.md`](../etapa0/DECISIONS.md) `D-05`.
- **Descrição:**
  - **Backend (`pytest`):** configuração (`pytest.ini` ou `pyproject.toml`) com `pytest-django`, `pytest-asyncio` e `factory-boy` (ou fixtures equivalentes), cobrindo:
    - Subida das configurações Django e conexão com PostgreSQL/Redis de teste.
    - `GET /api/health/` retornando `200` (dependências ok) e `503` (simulando falha de PostgreSQL ou Redis).
    - `BaseService` validando rollback em exceção e disparo de `on_commit` apenas após commit bem-sucedido.
  - **Frontend (`Vitest`):** configuração `Vitest` (`D-05`) com testes unitários iniciais para `ui.store.js`, `vue-i18n` (`pt-BR`) e estrutura base de `ApiClient.js`.

---

## 4. Requisitos Não Funcionais (`RNF-01`..`RNF-06`)

| ID | Requisito | Descrição Verificável | Fonte |
|---|---|---|---|
| **`RNF-01`** | **Zero Segredos no Repositório** | Nenhum segredo real (`SECRET_KEY` real, senhas, `EVOLUTION_API_KEY`, credenciais SMTP) versionado; `.env` mantido no `.gitignore`. | [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L103 |
| **`RNF-02`** | **Imagens Enxutas e Rotação de Logs** | Imagens Docker base enxutas (`-slim`/`-alpine`) e configuração de `logging` (`json-file` com `max-size` e `max-file`) em `docker-compose.yml` para proteger os `6.8G` livres na VM. | [`etapa0/REPORT.md`](../etapa0/REPORT.md) §3 `[5/7]` |
| **`RNF-03`** | **Escala para 20 Atendentes** | Stack ASGI (`uvicorn[standard]`), PostgreSQL e Redis dimensionados para suportar 20 atendentes simultâneos sem gargalo estrutural. | [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L13, L73 |
| **`RNF-04`** | **Arquitetura POO e DAG Sem Ciclos** | Separação limpa de camadas (`TimeStampedModel`, `BaseService`, `DomainError`) preservando o DAG `core` ← `accounts` ← `whatsapp`/`contacts` ← `conversations` ← `reports`. | [`etapa0/DECISIONS.md`](../etapa0/DECISIONS.md) `D-02` |
| **`RNF-05`** | **Zero Colisão de Portas na VM** | Nenhuma porta já em uso na VM (`80`, `5432`, `6379`, `8080`, `3005`, `5434`) pode ser ocupada pelos serviços da Etapa 1. | [`etapa0/REPORT.md`](../etapa0/REPORT.md) §3 `[7/7]` |
| **`RNF-06`** | **Reinício Automático** | Todos os 6 containers configurados com `restart: unless-stopped` para recuperação automática após queda de energia ou falhas contínuas. | [`02-proposta-etapas.md`](../../../02-proposta-etapas.md) L89, L104 |

---

## 5. Interfaces e Contratos Esperados

### 5.1 Contrato HTTP — `GET /api/health/`
- **Autenticação:** Pública (sem token JWT, para uso por Docker healthcheck e monitoramento).
- **Resposta `200 OK` (PostgreSQL e Redis operacionais):**
  ```json
  {
    "status": "ok",
    "services": {
      "database": "ok",
      "redis": "ok"
    }
  }
  ```
- **Resposta `503 Service Unavailable` (falha em PostgreSQL e/ou Redis):**
  ```json
  {
    "status": "error",
    "services": {
      "database": "ok | error",
      "redis": "ok | error"
    }
  }
  ```

### 5.2 Contratos POO — Backend (`apps/core/` e `apps/accounts/`)
- **`apps/core/models.py`:**
  - `TimeStampedModel(models.Model)`: `Meta.abstract = True`, campos `created_at` (`DateTimeField(auto_now_add=True)`) e `updated_at` (`DateTimeField(auto_now=True)`).
- **`apps/core/exceptions.py`:**
  - `DomainError(Exception)` (exceção base de domínio).
  - `ValidationDomainError(DomainError)` (erro de validação de regra de negócio).
  - `PermissionDeniedError(DomainError)` (erro de permissão de domínio).
- **`apps/core/services.py`:**
  - `BaseService`: classe base abstrata que encapsula a execução dentro de `transaction.atomic()` e disponibiliza registro de callbacks pós-commit via `transaction.on_commit(...)`.
- **`apps/accounts/models.py`:**
  - `User(AbstractUser)`: model mínimo registrado em `AUTH_USER_MODEL = "accounts.User"`.

### 5.3 Contratos — Frontend (`frontend/src/`)
- **`ApiClient.js`:**
  - Instância HTTP configurada para base `/api`, com suporte a interceptors de request/response JWT, mecanismo de refresh *single-flight* (fila/promessa compartilhada para evitar múltiplos refresh concorrentes) e método `postMultipart(url, formData, config)` com suporte a progresso de upload.
- **`ui.store.js` (Pinia):**
  - Estado reativo de tema (`dark` / `light`), ação de alternância (`toggleTheme` / `setTheme`) aplicando/removendo a classe `dark` no elemento raiz (`document.documentElement`) e persistência local.
- **`i18n` (`vue-i18n`):**
  - Locale padrão `pt-BR` com estrutura de mensagens preparada para futuras traduções.

### 5.4 Variáveis Esperadas em `.env.example`
- **Django:** `DJANGO_SETTINGS_MODULE`, `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`
- **Banco / Cache / Broker:** `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT`, `DATABASE_URL`, `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`
- **Evolution API:** `EVOLUTION_BASE_URL`, `EVOLUTION_API_KEY`, `EVOLUTION_INSTANCE_NAME`
- **Mídia e Feature Flags:** `MEDIA_ROOT`, `MAX_UPLOAD_SIZE_MB`, `MEDIA_RETENTION_DAYS`, `ENABLE_WHATSAPP_BUTTONS`
- **SMTP Zimbra:** `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`
- **Frontend:** variáveis `VITE_*` necessárias ao proxy/API/WS.

---

## 6. Critérios de Aceite Verificáveis

1. `docker compose up -d` sobe os 6 containers (`db`, `redis`, `backend`, `celery_worker`, `celery_beat`, `frontend`) sem erros de migração inicial e todos reportam status `healthy`.
2. `GET /api/health/` responde HTTP `200` no ambiente saudável e HTTP `503` quando há falha simulada de PostgreSQL ou Redis.
3. Política `restart: unless-stopped` e rotação de logs configuradas em todos os 6 serviços no `docker-compose.yml`.
4. Suíte `pytest` executa e passa **100%** (subida de settings/conexões, `/api/health/` `200`/`503`, `BaseService` rollback/`on_commit`).
5. Suíte `Vitest` executa e passa **100%** e o build de produção Vite conclui sem erros.
6. Nenhum segredo real presente no repositório; `.env` permanece ignorado pelo Git e `.env.example` contém todas as variáveis documentadas.
7. `MAP.md` na raiz e mapas secundários afetados (`docs/versions/v1/MAP.md`, `backend/MAP.md`, `frontend/MAP.md`, `tests/MAP.md`, etc.) atualizados antes do encerramento da etapa.

---

## 7. Lacunas e Informações Faltantes (Obrigatório — Regra Zero-Suposições)

Antes de elaborar `DECISIONS.md` definitivo ou iniciar qualquer código, o usuário precisa confirmar os seguintes pontos em aberto:

1. **Portas publicadas no host da VM (homologação/dev):**
   - Na Etapa 0 (`REPORT.md` §3 `[7/7]`), confirmou-se que as portas `80`, `5432`, `6379`, `8080`, `3005` e `5434` estão ocupadas e que `8000`, `8001`, `5173` e `8081` estão livres.
   - **Pergunta:** Quais portas exatas devem ser publicadas no host da VM no `docker-compose.yml` para `backend` (ex.: `8000:8000`) e `frontend` (ex.: `5173:5173`)? Confirmar também que `db` e `redis` permanecerão apenas na rede interna Docker, sem bind nas portas `5432`/`6379` do host.

2. **Versões-alvo de runtime e imagens Docker:**
   - **Pergunta:** Confirmar as versões exatas a fixar nos Dockerfiles e `docker-compose.yml`: Python (`python:3.12-slim` vs `python:3.11-slim`), PostgreSQL (`postgres:16-alpine`), Redis (`redis:7-alpine`), Node (`node:20-alpine`) e Django (`5.1+`).

3. **Criação de `.env` local para validação da Etapa 1:**
   - **Pergunta:** Autoriza criar um arquivo `.env` local na VM (já ignorado pelo `.gitignore`) com credenciais temporárias de desenvolvimento/teste durante a execução da Etapa 1 para validar `docker compose up` e `pytest` (sem utilizar segredos reais de produção)?

4. **Política frente ao espaço livre em disco na VM (`6.8G` livres):**
   - Na Etapa 0 (`REPORT.md` §3 `[5/7]`), foi observado `6.8G` livres em `/` (`81%` de uso), com `4.694GB` recuperáveis em Docker Build Cache.
   - **Pergunta:** O Docker Build Cache existente deve ser mantido intocado, ou há autorização para limpeza (`docker builder prune`) caso falte espaço em disco durante o build das imagens da Etapa 1?

5. **Parâmetros iniciais de concorrência para 20 atendentes:**
   - **Pergunta:** Confirmar os parâmetros iniciais desejados para o dimensionamento de 20 atendentes: quantidade de workers do `uvicorn` em produção (vs `--reload` em desenvolvimento), `--concurrency` do `celery_worker` e `CONN_MAX_AGE` para conexões PostgreSQL.
