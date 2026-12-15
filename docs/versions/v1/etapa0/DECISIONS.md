# DECISIONS — v1 / Etapa 0: Pré-Voo Operacional na VM, Baseline do Repositório e Fechamento Arquitetural Pré-Etapa 1

**Versão:** `v1`  
**Etapa:** `etapa0`  
**Status:** `APROVADO` (Gate [`AGENTS.md`](../../../../AGENTS.md) §3.2.3 aprovado pelo usuário)  
**Baseado em:** [`SPEC.md`](SPEC.md)  

---

## 1. Síntese das Fontes Consultadas e Neutralização de *Drifts*

Seguindo a hierarquia de fonte de verdade definida em [`AGENTS.md`](../../../../AGENTS.md) §2.3:

1. **Nível 1 (em construção / sujeito a aprovação):** este `DECISIONS.md`.
2. **Nível 2 (fonte consolidada do MVP):** [`docs/02-proposta-etapas.md`](../../../02-proposta-etapas.md) e [`docs/03-duvidas-em-aberto.md`](../../../03-duvidas-em-aberto.md).
3. **Nível 3 (referência técnica inicial):** [`docs/01-analise-chatwoot.md`](../../../01-analise-chatwoot.md) e `docs/analise/*` (`backend.md`, `frontend.md`, `whatsapp-evolution.md`).

Complementado pelas auditorias verificadas no board do swarm (`#7` `arch-auditor`, `#8` `frontend-auditor`, `#9` `evolution-auditor`, `#11` `verifier`).

### *Drifts* Neutralizados Antes da Etapa 1

| Tema | Referência Inicial (01/12) | Fonte Consolidada (09/12) + Código de Referência | Posição Adotada neste `DECISIONS.md` |
|---|---|---|---|
| **Instâncias WhatsApp** | Instância única / `WhatsAppStatusView` | Empresa única com múltiplas `WhatsAppInstance` já conectadas e `default_team` obrigatória | `WhatsAppInstance` em `apps/whatsapp/` + `WhatsAppInstancesView.vue` |
| **Autenticação Webhook (`body.apikey`)** | `whatsapp-evolution.md` desaconselha `body.apikey`; `02-proposta` cita `apikey` no body sem distinguir global vs instância | Em `referencias/evolution-api/src/api/services/channel.service.ts` L447-459, `body.apikey` envia `this.token` (**token da instância**), não a Global API Key | Ajustar Etapa 3 para validar contra o token da instância (ou `webhook.headers`/`jwt_key`) + filtro de rede Docker/IP |
| **Grupos (`GROUPS_UPDATE` vs `GROUP_UPDATE`)** | Webhook de atualização de grupo assumido como funcional | Bug no código de referência (`event.controller.ts` L157 registra `GROUP_UPDATE` no singular, descartando `GROUPS_UPDATE`) | Validar na VM (v2.3.7) e manter `findGroupInfos` como mecanismo obrigatório nas Etapas 4 e 12 |
| **Mídia `180 MB` e Disco** | Sem teto de `180 MB` em `whatsapp-evolution.md` | `02-proposta` exige `180 MB` streaming + 100 dias; porém Evolution limita JSON a `136mb`, usa `multer.memoryStorage()` e a VM tem `6,7–6,9 GB` livres | Formalizar mitigações para Etapa 10 (URL interna no `sendMedia`, timeout estendido, limpeza por cota e expansão de disco/volume) |
| **Scaffold Frontend & OpenAPI** | `vue-i18n` ausente, dark mode opcional, OpenAPI na Etapa 5 | `pt-BR` com estrutura `i18n` + modo escuro obrigatório no MVP | Antecipar `vue-i18n`, `darkMode: 'class'` e `Vitest` para Etapa 1; `drf-spectacular` para Etapa 2 |
| **Equipes (`Team` / `TeamMembership`)** | Listados na Etapa 8 | Exigidos como FK obrigatória já na Etapa 3 (`default_team`) e isolamento nas Etapas 4–7 | Antecipar `Team` e `TeamMembership` + `GET/POST /api/v1/teams/` para Etapa 2 |

---

## 2. Decisões Técnicas Detalhadas da Etapa 0

### 2.1 Script de Pré-Voo Somente Leitura (`scripts/preflight_vm.sh`)

O script `scripts/preflight_vm.sh` será um utilitário Bash portável (Ubuntu/Linux, `set -u`, sem `set -e` global para permitir degradação graciosa entre blocos independentes) e **estritamente somente leitura** (`RNF-01`).

#### Flags CLI e Variáveis de Ambiente

- **Flags CLI suportadas:**
  - `-h`, `--help`: exibe ajuda com uso, flags e variáveis de ambiente e retorna código `0`.
  - `--format <text|json>`: sobrescreve `OUTPUT_FORMAT` (padrão: `text`). Qualquer valor diferente de `text` ou `json` imprime erro em `stderr` e retorna código `2`.
  - `--evolution-container <val>`: sobrescreve `EVOLUTION_CONTAINER`.
  - `--evolution-url <val>`: sobrescreve `EVOLUTION_URL`.
  - `--instance <val>`: sobrescreve `INSTANCE_NAME`.
  - `--zimbra-host <val>`: sobrescreve `ZIMBRA_HOST`.
  - `--zimbra-port <val>`: sobrescreve `ZIMBRA_PORT`.
  - `--use-container-apikey`: quando `EVOLUTION_API_KEY` estiver vazia e `EVOLUTION_CONTAINER` + `docker` disponíveis, lê `AUTHENTICATION_API_KEY` internamente em memória via `docker inspect` apenas para consultar `[3/7]` e `[4/7]`, aplicando sanitização `***REDACTED***` (nunca exibida em `stdout`/`stderr`). Sem esta flag e sem `EVOLUTION_API_KEY`, `[3/7]` e `[4/7]` reportam `SKIPPED`.
- **Variáveis de Ambiente (todas opcionais; nenhuma obrigatória para rodar os blocos independentes):**
  - `EVOLUTION_CONTAINER` *(alias aceito: `EVOLUTION_CONTAINER_NAME`)* — nome/ID do container da Evolution na VM.
  - `EVOLUTION_URL` *(alias aceito: `EVOLUTION_BASE_URL`)* — URL base da Evolution para consulta `GET /webhook/find/<instancia>`.
  - `EVOLUTION_API_KEY` — chave usada apenas no header `-H "apikey: ..."` do `curl`; **nunca** exibida em claro.
  - `INSTANCE_NAME` *(alias aceito: `EVOLUTION_INSTANCE_NAME`)* — nome da instância a consultar (padrão: `suporte_glpi`, conforme `docs/03-duvidas-em-aberto.md` L20).
  - `ZIMBRA_HOST` *(alias aceito: `ZIMBRA_SMTP_HOST`)* — hostname/IP do servidor SMTP Zimbra.
  - `ZIMBRA_PORT` *(alias aceito: `ZIMBRA_SMTP_PORT`)* — porta SMTP Zimbra (ex.: `587` ou `465`).
  - `OUTPUT_FORMAT` — `text` (padrão) ou `json`.

#### Os 7 Blocos de Verificação Read-Only (`[1/7]` a `[7/7]`)

| Bloco | Requisito | Comandos Read-Only Executados | Condição de `SKIPPED` / `DOCKER_UNAVAILABLE` |
|---|---|---|---|
| **`[1/7]` Rede Docker e Hostname** | `RF-01` | `docker network ls` e `docker inspect "$EVOLUTION_CONTAINER" --format '{{json .NetworkSettings.Networks}}'` | `SKIPPED` se `docker` ausente ou `EVOLUTION_CONTAINER` vazio; `DOCKER_UNAVAILABLE` se `docker info` falhar |
| **`[2/7]` Env Vars Auth/Webhook Evolution** | `RF-02` | `docker inspect "$EVOLUTION_CONTAINER" --format '{{range .Config.Env}}{{println .}}{{end}}'` filtrado para `AUTHENTICATION_*` e `WEBHOOK_*`, com mascaramento obrigatório | `SKIPPED` se `docker` ausente ou `EVOLUTION_CONTAINER` vazio; `DOCKER_UNAVAILABLE` se `docker info` falhar |
| **`[3/7]` Eventos de Grupo (`GROUPS_UPDATE` vs `GROUP_UPDATE`)** | `RF-03` | `curl -fsS --max-time 10 -H "apikey: $EVOLUTION_API_KEY" "$EVOLUTION_URL/webhook/find/$INSTANCE_NAME"` avaliando eventos configurados | `SKIPPED` se `curl` ausente ou `EVOLUTION_URL`/`EVOLUTION_API_KEY` vazios |
| **`[4/7]` Configuração Atual do Webhook** | `RF-04` | Reaproveita/consulta `GET "$EVOLUTION_URL/webhook/find/$INSTANCE_NAME"` extraindo `enabled`, `url`, `webhookByEvents`/`byEvents`, `webhookBase64`/`base64` e mascarando headers/segredos | `SKIPPED` se `curl` ausente ou `EVOLUTION_URL`/`EVOLUTION_API_KEY` vazios |
| **`[5/7]` Disco e Recursos Docker** | `RF-05` | `df -h .` e, se Docker disponível, `docker system df` | `df` ausente → `SKIPPED`; Docker indisponível → `df` roda normalmente e parte Docker marca `DOCKER_UNAVAILABLE` |
| **`[6/7]` Conectividade SMTP Zimbra** | `RF-06` | `nc -vz -w 5 "$ZIMBRA_HOST" "$ZIMBRA_PORT"` e `openssl s_client` (`-starttls smtp` na porta `587` ou `-connect` direto na `465`, com `</dev/null`) sem enviar e-mail | `SKIPPED` se `ZIMBRA_HOST` ou `ZIMBRA_PORT` vazios, ou se `nc`/`openssl` ausentes |
| **`[7/7]` Portas TCP em Escuta na VM** | `RF-07` | `ss -tulnp` filtrado para portas relevantes (`80, 443, 3000, 5173, 5432, 6379, 8000, 8080`) | `SKIPPED` se `ss` ausente |

#### Sanitização Obrigatória de Segredos (`RNF-02`)

- Função dedicada `mask_secret` e filtro pós-coleta que:
  1. Substitui qualquer ocorrência literal do valor de `EVOLUTION_API_KEY` na saída por `***REDACTED***`.
  2. Mascara valores de variáveis cujo nome contenha `KEY`, `TOKEN`, `PASSWORD`, `SECRET` ou `PASS` (`VAR=***REDACTED***`).
  3. Mascara campos `"apikey"`, `"token"`, `"authorization"`, `"x-api-key"` em payloads JSON retornados pela Evolution antes de imprimir.
- Nenhum comando imprime o header `-H "apikey: ..."` no terminal.

#### Exit Codes e Degradação Graciosa

- `0`: execução concluída (mesmo que blocos individuais tenham resultado `SKIPPED`, `WARN` ou `DOCKER_UNAVAILABLE`, pois o objetivo do pré-voo é coletar o máximo possível em um único passo sem abortar no primeiro item ausente).
- `1`: erro inesperado de execução interna do script.
- `2`: argumentos CLI inválidos (ex.: `--format invalid` ou flag desconhecida).

---

### 2.2 Baseline Git & `.gitignore` (`RF-08`)

A execução dos comandos abaixo foi **aprovada no Gate de Aprovação Humana** (lacunas #9, #10 e #11 de `SPEC.md`):

- **Inicialização Git (lacuna #9):** `git init -b main` (sem `git commit` automático na Fase A).
- **Regras para `.gitignore` na raiz (lacunas #10 e #11):** `referencias/` ignorada e `teste_ptt.b64` mantido versionado:
  ```gitignore
  # Segredos e ambiente local
  .env
  .env.*
  !.env.example
  *.pem
  *.key

  # Python / Pytest
  __pycache__/
  *.py[cod]
  *$py.class
  .pytest_cache/
  .venv/
  venv/
  .coverage
  htmlcov/

  # Node / Frontend (etapas futuras)
  node_modules/
  dist/
  .vite/

  # Sistema operacional e editores
  .DS_Store
  Thumbs.db
  *.swp
  *.swo

  # Terceiros somente leitura (aprovado lacuna #10)
  referencias/

  # Amostra PTT mantida versionada como fixture de referência (aprovado lacuna #11)
  # teste_ptt.b64
  ```

---

## 3. Registro de Decisões Arquiteturais Pré-Etapa 1 (Para Aprovação no Gate)

Estas decisões **não** criam código na Etapa 0, mas precisam ser aprovadas agora para que a Etapa 1 comece sem contradições ou retrabalho de migrações/contratos:

| # | Decisão Proposta (`SPEC.md`) | Recomendação Fundamentada | Impacto nas Etapas | Status |
|---|---|---|---|---|
| **D-01** | **Antecipar `Team` e `TeamMembership` para Etapa 2 (`RF-11`)** | Criar models `Team` e `TeamMembership` em `apps/accounts/` e expor `GET/POST /api/v1/teams/` já na Etapa 2 (mantendo transferência com justificativa e reatribuição na Etapa 8). | Desbloqueia `WhatsAppInstance.default_team` (Etapa 3), `Conversation.team` (Etapa 4), filtros por equipe (Etapa 5), `InboxConsumer` (Etapa 6) e `WhatsAppInstancesView.vue` (Etapa 7). | `[APROVADO]` |
| **D-02** | **Alocar `WhatsAppInstance` em `apps/whatsapp/` (`RF-12`)** | Definir `WhatsAppInstance` em `apps/whatsapp/` com `default_team = ForeignKey("accounts.Team", on_delete=PROTECT)` e eliminar model `Inbox` separado. | Mantém o DAG de apps sem ciclos (`core` ← `accounts` ← `whatsapp`/`contacts` ← `conversations` ← `reports`). | `[APROVADO]` |
| **D-03** | **Congelar `AUTH_USER_MODEL = "accounts.User"` na Etapa 1 (`RF-13`)** | Definir `User(AbstractUser)` em `apps/accounts/` antes da 1ª migração inicial do projeto. | Evita reset destrutivo de histórico de migrações na Etapa 2. | `[APROVADO]` |
| **D-04** | **Servidor ASGI único `uvicorn[standard]` + healthcheck PID no `celery_beat` (`RF-14`)** | Padronizar **`uvicorn[standard]`** (`uvicorn config.asgi:application`) desde a Etapa 1 (menor overhead para 20 atendentes) e usar healthcheck por processo/PID no `celery_beat` (que não tem tasks até Etapa 10). | Elimina ambiguidade `daphne` vs `uvicorn` e evita falso `unhealthy` no `celery_beat` na Etapa 1. | `[APROVADO]` |
| **D-05** | **Antecipar `vue-i18n`, modo escuro e `Vitest` para Etapa 1 (`RF-15`)** | Incluir `vue-i18n` (`pt-BR`), `darkMode: 'class'` com tokens semânticos CSS e `Vitest` já no scaffold `frontend/` da Etapa 1. | Evita refatoração em massa de strings e classes `dark:` na Etapa 7 e permite testes frontend desde o dia 1. | `[APROVADO]` |
| **D-06** | **Habilitar `drf-spectacular` na Etapa 2 e congelar contrato WS antes da Etapa 6 (`RF-16`)** | Ativar OpenAPI/Swagger na Etapa 2 (antecipado da Etapa 5) e congelar documento único de eventos WS (`UPPERCASE` enums, `conversation.assigned`, `message.deleted`, `contact.approval_updated`) antes da Etapa 6. | Permite paralelização segura entre frontend e backend a partir da Etapa 2. | `[APROVADO]` |
| **D-07** | **Autenticação de webhook via token da instância / headers + rede Docker (`RF-17`)** | Na Etapa 3, `WebhookAuthenticator` deve validar `body.apikey` contra o **token da instância** (`this.token`, conforme código real da Evolution), não contra `AUTHENTICATION_API_KEY` global, ou usar `webhook.headers`/`jwt_key` + filtro de rede Docker/IP. | Evita falha de autenticação `401`/`403` nos webhooks reais da Evolution v2.3.7. | `[APROVADO]` |
| **D-08** | **Mitigação de RAM e disco para mídia até `180 MB` (`RF-18`)** | Na Etapa 10, enviar arquivos grandes no `sendMedia` via **URL interna** (evitando limite `136mb` JSON e pico de RAM Base64 na Evolution), usar timeout HTTP estendido no `getBase64FromMediaMessage`, adicionar limpeza preventiva por cota de disco (além dos 100 dias) e avaliar expansão de disco/volume na VM (atualmente `6,7–6,9 GB` livres). | Previne HTTP `413`, OOM killer no container Evolution e esgotamento de disco na VM. | `[APROVADO]` |

---

## 4. Plano de Testes Obrigatórios (Worker Paralelo de Testes — Pós-Aprovação)

Os testes devem rodar offline em ambiente de sandbox **sem Docker daemon** (`RNF-04`), usando binários simulados via `PATH` temporário (`tempfile.TemporaryDirectory` / `tmp_path`). Para compatibilidade com hosts Linux sem `pytest`/`pip` instalado no sistema base, os módulos de teste devem utilizar `unittest.TestCase` (executáveis diretamente via `python3 -m unittest` e igualmente compatíveis com `pytest`):

1. **`tests/etapa0/test_preflight_script.py`:**
   - **Sintaxe e permissão:** `bash -n scripts/preflight_vm.sh` retorna `0` e arquivo possui bit executável (`os.X_OK`).
   - **Ajuda e CLI:** `--help` / `-h` retorna `0` e documenta flags e variáveis; `--format invalid` retorna `2`.
   - **Execução completa com mocks (`OUTPUT_FORMAT=text` e `json`):** cria stubs executáveis em `tmp_path/bin` para `docker`, `curl`, `df`, `ss`, `nc`, `openssl`; valida execução dos 7 blocos (`[1/7]`..`[7/7]`) e parsing válido em modo `json`.
   - **Anti-vazamento de segredos (`RNF-02`):** injeta `EVOLUTION_API_KEY="secret-test-key-999"` e simula retorno do `docker inspect` / `curl` contendo tokens e `apikey`; garante que `"secret-test-key-999"` e valores de `PASSWORD`/`SECRET`/`TOKEN` **nunca** apareçam em `stdout` ou `stderr`.
   - **Degradação graciosa:**
     - `docker info` retornando erro → blocos dependentes de Docker reportam `DOCKER_UNAVAILABLE`, enquanto `df` (`[5/7]`) e `ss` (`[7/7]`) continuam executando e o script finaliza com exit code `0`.
     - Variáveis opcionais ausentes (`EVOLUTION_CONTAINER`, `EVOLUTION_URL`, `ZIMBRA_HOST`) → blocos dependentes reportam `SKIPPED` sem quebrar a execução.
2. **`tests/etapa0/test_repo_baseline.py`:**
   - **`.gitignore`:** verifica existência na raiz e presença obrigatória de `.env`, `.env.*`, `!.env.example`, `*.pem`, `*.key`, `__pycache__/`, `.pytest_cache/`, `node_modules/`, além das regras confirmadas no gate para `referencias/` e `teste_ptt.b64`.
   - **Integridade de mapas e docs da Etapa 0:** verifica existência de `MAP.md`, `docs/MAP.md`, `docs/versions/MAP.md`, `docs/versions/v1/MAP.md`, `docs/versions/v1/etapa0/SPEC.md` e `docs/versions/v1/etapa0/DECISIONS.md`.

---

## 5. Divisão Estrita de Propriedade de Arquivos (Execução Pós-Aprovação)

Seguindo [`AGENTS.md`](../../../../AGENTS.md) §3.2.4 (zero colisão entre codificação e testes):

| Papel | Arquivos Exclusivos | Proibições |
|---|---|---|
| **Worker de Codificação** | `.gitignore`, `scripts/preflight_vm.sh`, inicialização Git (se aprovada), atualização final de mapas (se houver alteração pós-execução) e `docs/versions/v1/etapa0/REPORT.md` (somente após testes 100% verdes) | Não edita `tests/etapa0/*` nem `referencias/*` |
| **Worker Paralelo de Testes** | `tests/etapa0/__init__.py`, `tests/etapa0/conftest.py` (se necessário), `tests/etapa0/test_preflight_script.py`, `tests/etapa0/test_repo_baseline.py` | Não edita código de produção (`.gitignore`, `scripts/*`), docs nem `referencias/*` |

---

## 6. Checklist de Aprovação Humana (Gate [`AGENTS.md`](../../../../AGENTS.md) §3.2.3)

Para liberar a execução da Etapa 0 e desbloquear a Etapa 1, o usuário precisa aprovar/responder:

- [x] **Aprovar `SPEC.md` e `DECISIONS.md` da v1 / Etapa 0.**
- [x] **Responder Lacunas Git/Baseline (`SPEC.md` §7b, itens 9–11):**
  - Confirmar inicialização Git (`git init -b main`) e nome do branch principal.
  - Confirmar inclusão de `referencias/` no `.gitignore`.
  - Confirmar que `teste_ptt.b64` permanece versionado (não entra no `.gitignore`).
- [x] **Aprovar Decisões Pré-Etapa 1 (`D-01` a `D-08` / `SPEC.md` §7c, itens 12–17):**
  - `D-01`: Antecipação de `Team`/`TeamMembership` + `GET/POST /api/v1/teams/` para Etapa 2.
  - `D-02` e `D-03`: `WhatsAppInstance` em `apps/whatsapp/` (sem `Inbox`) e `AUTH_USER_MODEL = "accounts.User"` na Etapa 1.
  - `D-04`: Servidor ASGI único (`uvicorn[standard]`) + healthcheck por PID no `celery_beat`.
  - `D-05` e `D-06`: Antecipação de `vue-i18n`, modo escuro e `Vitest` para Etapa 1; `drf-spectacular` para Etapa 2 e congelamento WS antes da Etapa 6.
  - `D-07`: Auth webhook por token da instância / `headers` / `jwt_key` + rede Docker.
  - `D-08`: Estratégia de mitigação RAM/disco para mídia de até `180 MB`.
- [x] **Aprovar geração de `scripts/preflight_vm.sh` na Etapa 0 com execução na VM em seguida (`SPEC.md` §7a, itens 1–8).**
