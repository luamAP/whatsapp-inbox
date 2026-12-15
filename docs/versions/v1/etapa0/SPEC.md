# SPEC — v1 / Etapa 0: Pré-Voo Operacional na VM, Baseline do Repositório e Fechamento Arquitetural Pré-Etapa 1

**Versão:** `v1`  
**Etapa:** `etapa0`  
**Status:** Aguardando elaboração de `DECISIONS.md` e Gate de Aprovação Humana (`AGENTS.md`)  
**Fontes de Verdade Consultadas:**
- [`AGENTS.md`](../../../../AGENTS.md), [`MAP.md`](../../../../MAP.md), [`docs/MAP.md`](../../../MAP.md), [`referencias/MAP.md`](../../../../referencias/MAP.md)
- [`docs/02-proposta-etapas.md`](../../../02-proposta-etapas.md)
- [`docs/03-duvidas-em-aberto.md`](../../../03-duvidas-em-aberto.md)
- Achados verificados da auditoria inicial no board do swarm (`#7` `arch-auditor`, `#8` `frontend-auditor`, `#9` `evolution-auditor`, `#11` `verifier`)

---

## 1. Identificação e Objetivo da Etapa 0 (`v1`)

A **Etapa 0** precede a Etapa 1 de implementação e tem três objetivos específicos:

1. **Pré-voo operacional na VM (somente leitura):** estruturar e viabilizar a coleta segura das **7 pendências de confirmação na VM** listadas em `docs/02-proposta-etapas.md` (L36-47), que condicionam decisões concretas das Etapas 1, 2, 3, 4, 10, 12 e 13.
2. **Fechamento formal de decisões arquiteturais pré-Etapa 1:** consolidar para aprovação humana os ajustes arquiteturais identificados nas auditorias (`#7`, `#8`, `#9`, `#11`) antes da criação de `backend/`, `frontend/`, `docker-compose.yml` e da primeira migração Django, evitando bloqueios e *drifts* nas Etapas 1–3 e seguintes.
3. **Baseline seguro do repositório:** estabelecer o controle de versão Git, o `.gitignore` (protegendo segredos e código de terceiros em `referencias/`) e o script somente leitura de pré-voo (`scripts/preflight_vm.sh`), com validação automatizada via `pytest` executada em paralelo por worker/subagente de testes.

---

## 2. Escopo (Inclusões e Exclusões Explícitas)

### 2.1 Inclusões
- Levantamento formal (`SPEC.md`) e definição técnica (`DECISIONS.md`) da Etapa 0.
- Criação de `.gitignore` na raiz do repositório e definição do baseline Git (sujeita à confirmação das lacunas de Git/baseline).
- Criação do script somente leitura `scripts/preflight_vm.sh` para coleta sanitizada das verificações de pré-voo na VM.
- Criação e execução em paralelo de suíte de testes automatizados (`pytest`) validando `scripts/preflight_vm.sh` (comandos mockados, sem dependência de Docker daemon) e regras de sanitização/baseline.
- Consolidação formal das decisões pré-Etapa 1 pendentes de aprovação humana.
- Atualização dos mapas do repositório (`MAP.md`, `docs/MAP.md` e novos `MAP.md` de `docs/versions/` conforme `AGENTS.md`) e geração do `REPORT.md` após aprovação e conclusão dos testes.

### 2.2 Exclusões Explícitas
- **NÃO** cria `backend/`, `frontend/`, `deploy/`, `docker-compose.yml` nem `.env.example` (escopo da Etapa 1 e Etapa 13).
- **NÃO** cria apps Django, models, migrações, endpoints REST/WebSocket nem componentes Vue.
- **NÃO** modifica nenhum arquivo em `referencias/` (pasta estritamente somente leitura).
- **NÃO** modifica, reinicia ou reconfigura Evolution API, Nginx ou Chatwoot em produção/VM.
- **NÃO** executa ações destrutivas ou de escrita na infraestrutura da VM.

---

## 3. Requisitos Funcionais (`RF`)

### 3.1 Coleta Segura e Somente Leitura das 7 Pendências da VM

| ID | Requisito | Rastreabilidade (Fontes) |
|---|---|---|
| **RF-01** | **Rede Docker da Evolution e hostname:** verificar via comandos somente leitura (`docker network ls`, `docker inspect`) o nome exato da rede Docker onde a Evolution API está anexada (`evolutionapi_default` vs `evolution_default`) e confirmar o hostname `evolution_api` acessível na rede. | `docs/02-proposta-etapas.md` L40, L75, L147, L484; `docs/03-duvidas-em-aberto.md` L11-15; `#9`; `#11` |
| **RF-02** | **Exposição de token na Evolution (`AUTHENTICATION_EXPOSE_IN_FETCH_INSTANCES`):** inspecionar de forma somente leitura as variáveis de ambiente do container da Evolution para confirmar se `AUTHENTICATION_EXPOSE_IN_FETCH_INSTANCES=true` está habilitado. | `docs/02-proposta-etapas.md` L41, L148; `docs/03-duvidas-em-aberto.md` L37-38; `#9`; `#11` |
| **RF-03** | **Eventos de atualização de grupo (`GROUPS_UPDATE` vs `GROUP_UPDATE`):** verificar a configuração de eventos de webhook na instância `suporte_glpi` da Evolution v2.3.7 na VM e registrar se atualizações de grupo chegam via webhook ou se será obrigatória a sincronização via `findGroupInfos`. | `docs/02-proposta-etapas.md` L42, L184, L453; `docs/03-duvidas-em-aberto.md` L39; `#9`; `#11` |
| **RF-04** | **Configuração atual do webhook `suporte_glpi`:** consultar de forma somente leitura a configuração atual do webhook da instância `suporte_glpi` (`webhookByEvents`, `webhookBase64`, `url` atual e headers) para subsidiar a decisão entre adaptar o endpoint ou reconfigurar via `/webhook/set/suporte_glpi` no deploy. | `docs/02-proposta-etapas.md` L43, L149, L485; `docs/03-duvidas-em-aberto.md` L29-36; `#9` |
| **RF-05** | **Espaço em disco na VM (`6,7–6,9 GB` livres vs `180 MB` / `100 dias`):** coletar uso atual de disco e recursos Docker (`df -h`, `docker system df`) para subsidiar a decisão de capacidade frente ao teto de `180 MB` por arquivo e retenção de `100 dias`. | `docs/02-proposta-etapas.md` L44, L388, L486; `docs/03-duvidas-em-aberto.md` L138-146; `#9`; `#11` |
| **RF-06** | **Conectividade SMTP Zimbra:** testar conectividade de rede/TLS da VM com o servidor SMTP institucional do Zimbra (host, porta e STARTTLS/TLS) sem enviar e-mails nem expor credenciais. | `docs/02-proposta-etapas.md` L45, L113, L487; `docs/03-duvidas-em-aberto.md` L65; `#9` |
| **RF-07** | **Portas livres na VM para testes via IP:** inspecionar portas TCP em escuta na VM (`ss -tulnp`) para identificar portas disponíveis para homologação via IP enquanto o Chatwoot permanece ativo. | `docs/02-proposta-etapas.md` L46, L76, L488; `docs/03-duvidas-em-aberto.md` L25-27; `#9` |

### 3.2 Baseline do Repositório e Validação Automatizada

| ID | Requisito | Rastreabilidade (Fontes) |
|---|---|---|
| **RF-08** | **Baseline Git e `.gitignore`:** estabelecer `.gitignore` na raiz do repositório garantindo que segredos (`.env` e variantes locais), caches/builds/dependências (`__pycache__`, `.pytest_cache`, `node_modules`, volumes locais) e o diretório somente leitura `referencias/` (conforme decisão aprovada em lacunas) não sejam versionados acidentalmente. | `AGENTS.md` §1.4; `docs/03-duvidas-em-aberto.md` L21; `#9` |
| **RF-09** | **Script somente leitura de pré-voo (`scripts/preflight_vm.sh`):** disponibilizar script CLI executável que execute as checagens `RF-01` a `RF-07` de forma estritamente não destrutiva, trate graciosamente comandos/variáveis ausentes ou Docker daemon indisponível (reportando `DOCKER_UNAVAILABLE` / `SKIPPED` sem abortar todo o diagnóstico) e aplique sanitização de segredos na saída. | `docs/02-proposta-etapas.md` L36-47; `#9` |
| **RF-10** | **Validação automatizada (`pytest`) sem Docker daemon:** manter suíte de testes automatizados (criada e executada em paralelo por worker/subagente dedicado) validando o comportamento do script `scripts/preflight_vm.sh` com mocks de binários (`docker`, `curl`, `df`, `ss`, `nc`, `openssl`), sanitização de segredos e cobertura de `.gitignore`. | `AGENTS.md` §3.2.4; `#9` |

### 3.3 Congelamento Formal de Decisões Pré-Etapa 1 (Para Aprovação Humana)

Os requisitos abaixo definem os itens que devem ser formalmente apresentados em `DECISIONS.md` e aprovados pelo usuário antes de iniciar a Etapa 1:

| ID | Requisito de Fechamento Arquitetural | Rastreabilidade (Fontes) |
|---|---|---|
| **RF-11** | **Antecipação de `Team` e `TeamMembership` para a Etapa 2:** antecipar os models `Team` e `TeamMembership` (em `apps/accounts/`) e o endpoint básico `GET/POST /api/v1/teams/` para a Etapa 2, desbloqueando `WhatsAppInstance.default_team` (Etapa 3), `Conversation.team` (Etapa 4), filtros por equipe (Etapa 5), isolamento em `InboxConsumer` (Etapa 6) e `WhatsAppInstancesView.vue` (Etapa 7). | `docs/02-proposta-etapas.md` L155, L191, L232, L264, L299, L324; `#7`; `#11` |
| **RF-12** | **Localização de `WhatsAppInstance` em `apps/whatsapp/`:** resolver a ambiguidade de `02-proposta-etapas.md` L155 alocando `WhatsAppInstance` em `apps/whatsapp/` com `default_team = ForeignKey("accounts.Team", on_delete=PROTECT)` e sem model `Inbox` separado. | `docs/02-proposta-etapas.md` L155; `#7`; `#11` |
| **RF-13** | **Definição de `AUTH_USER_MODEL` antes da 1ª migração:** congelar `AUTH_USER_MODEL = "accounts.User"` (`User(AbstractUser)` em `apps/accounts/`) já na Etapa 1, antes de qualquer migração inicial. | `docs/02-proposta-etapas.md` L117; `#7`; `#11` |
| **RF-14** | **Servidor ASGI único e healthcheck de `celery_beat`:** definir um único servidor ASGI desde a Etapa 1 (`uvicorn[standard]` vs `daphne`, sujeito à escolha na seção de Lacunas) e definir healthcheck de `celery_beat` baseado em processo/PID (já que não possui tasks até a Etapa 10). | `docs/02-proposta-etapas.md` L89, L394, L492; `#7`; `#11` |
| **RF-15** | **Antecipação do scaffold frontend (`vue-i18n`, modo escuro e `Vitest`) para a Etapa 1:** incluir `vue-i18n` (`pt-BR`), tokens de modo escuro (`darkMode: 'class'`) e `Vitest` no scaffold `frontend/` já na Etapa 1 (em vez de adiar para a Etapa 7). | `docs/02-proposta-etapas.md` L24, L85-86, L294, L309; `docs/03-duvidas-em-aberto.md` L187-190; `#8`; `#11` |
| **RF-16** | **Habilitação antecipada de `drf-spectacular` (Etapa 2) e congelamento de contrato WebSocket:** habilitar geração OpenAPI via `drf-spectacular` já na Etapa 2 (antecipando de Etapa 5) e prever congelamento de contrato único de eventos WebSocket antes da Etapa 6. | `docs/02-proposta-etapas.md` L242, L267; `#8`; `#11` |
| **RF-17** | **Autenticação de webhook via token da instância / headers + rede Docker:** ajustar o contrato da Etapa 3 para reconhecer que a Evolution v2 envia em `body.apikey` o **token da instância** (`this.token`, quando `AUTHENTICATION_EXPOSE_IN_FETCH_INSTANCES=true`) e **não** a `AUTHENTICATION_API_KEY` global, prevendo validação contra o token da instância (ou `webhook.headers`/`jwt_key`) combinada com filtro de rede Docker/IP. | `docs/02-proposta-etapas.md` L15, L41, L157; `docs/03-duvidas-em-aberto.md` L37-38; `#9`; `#11` |
| **RF-18** | **Estratégia de mitigação de RAM e disco para mídia de até `180 MB`:** formalizar para aprovação as mitigações da Etapa 10 frente ao limite de `136mb` do `express.json`/`urlencoded` e `multer.memoryStorage()` na Evolution, ao buffering de `getBase64FromMediaMessage` e aos `6,7–6,9 GB` livres na VM (uso de URL interna em `sendMedia` para arquivos grandes, timeout HTTP estendido no download, limpeza preventiva por cota de disco além dos 100 dias e avaliação de expansão de disco/volume). | `docs/02-proposta-etapas.md` L22, L44, L386-397; `docs/03-duvidas-em-aberto.md` L138-146; `#9`; `#11` |

---

## 4. Requisitos Não Funcionais (`RNF`)

- **RNF-01 — Operação estritamente não destrutiva:** nenhum comando executado na Etapa 0 pode criar, alterar, reiniciar ou remover containers, redes, volumes, arquivos da Evolution API, Nginx ou Chatwoot.
- **RNF-02 — Segurança e zero vazamento de segredos:** `EVOLUTION_API_KEY`, tokens de instância, senhas SMTP ou quaisquer segredos nunca devem ser gravados em arquivos versionados nem impressos em claro em `stdout`, `stderr`, logs ou relatórios (`REPORT.md`). Valores sensíveis devem ser mascarados na saída do script de pré-voo.
- **RNF-03 — Rastreabilidade integral (Zero-Suposições):** todos os requisitos, comandos e decisões devem referenciar explicitamente sua fonte documental ou evidência verificada, sem inferências não confirmadas.
- **RNF-04 — Testabilidade offline / sem Docker daemon:** a suíte `pytest` da Etapa 0 deve executar integralmente em ambiente de sandbox sem acesso ao socket Docker, utilizando stubs/mocks determinísticos.
- **RNF-05 — Portabilidade Linux/Bash:** `scripts/preflight_vm.sh` deve rodar em ambiente Linux padrão (Ubuntu, conforme sistema de arquivos observado na VM em `#9`) utilizando ferramentas padrão de shell e tratando ausência opcional de utilitários (`docker`, `nc`, `openssl`, `curl`, `ss`).

---

## 5. Interfaces e Contratos Esperados

### 5.1 Interface CLI e Variáveis de Ambiente de `scripts/preflight_vm.sh`
- **Caminho esperado:** `scripts/preflight_vm.sh` (permissão executável).
- **Flags mínimas:**
  - `--help` / `-h`: exibe instruções de uso e variáveis opcionais suportadas.
  - Execução sem argumentos: executa todas as seções de verificação (`docker`, `evolution`, `webhook`, `disk`, `smtp`, `ports`) de forma somente leitura.
- **Variáveis de ambiente opcionais** (nunca obrigatórias para rodar o diagnóstico parcial; quando ausentes, a seção dependente reporta `SKIPPED` com instrução clara):
  - `EVOLUTION_CONTAINER_NAME` (para `docker inspect` na VM).
  - `EVOLUTION_BASE_URL` (URL local/VM para consulta somente leitura do webhook).
  - `EVOLUTION_API_KEY` (usada apenas em header `apikey` na chamada `curl` de leitura, **nunca** exibida na saída).
  - `EVOLUTION_INSTANCE_NAME` (ex.: `suporte_glpi`, conforme `docs/03-duvidas-em-aberto.md` L20).
  - `ZIMBRA_SMTP_HOST` e `ZIMBRA_SMTP_PORT` (para teste de conectividade TCP/STARTTLS).
- **Formato de saída sanitizada:**
  - Saída textual estruturada por seção (`[1/7]`..`[7/7]`), indicando claramente status (`OK`, `WARN`, `SKIPPED`, `DOCKER_UNAVAILABLE`, `ERROR`).
  - Mascaramento obrigatório de qualquer valor associado a `KEY`, `TOKEN`, `PASSWORD`, `SECRET` ou header `apikey` antes de imprimir variáveis de ambiente ou respostas HTTP.

### 5.2 Regras Mínimas de `.gitignore`
- Ignorar segredos e configurações locais: `.env`, `.env.*` (mantendo exceção explícita `!.env.example`), `*.pem`, `*.key`.
- Ignorar artefatos Python/testes: `__pycache__/`, `*.py[cod]`, `.pytest_cache/`, `.venv/`, `venv/`, `.coverage`, `htmlcov/`.
- Ignorar artefatos Node/Frontend: `node_modules/`, `dist/`, `.vite/`.
- Ignorar temporários de SO/editor: `.DS_Store`, `Thumbs.db`, `*.swp`.
- Ignorar pasta de terceiros `referencias/` (e tratamento de `teste_ptt.b64` conforme decisão do usuário na Seção 7).

### 5.3 Evidências Esperadas para o Futuro `REPORT.md` da Etapa 0
- Confirmação do estado do Git e regras aplicadas em `.gitignore`.
- Saída sanitizada da execução de `scripts/preflight_vm.sh` (e respostas reais obtidas na VM para as 7 pendências, ou registro explícito do que foi coletado na VM vs validado em sandbox).
- Registro literal dos comandos e resultados 100% verdes da suíte `pytest` executada pelo worker/subagente de testes.
- Lista de aprovações formais obtidas para as decisões pré-Etapa 1.
- Confirmação de atualização de `MAP.md`, `docs/MAP.md` e mapas de `docs/versions/`.

---

## 6. Critérios de Aceite da Etapa 0

1. `SPEC.md` e `DECISIONS.md` revisados e **aprovados explicitamente pelo usuário**, com todas as lacunas aplicáveis respondidas.
2. Baseline Git configurado conforme aprovação do usuário e `.gitignore` impedindo versionamento de segredos e de `referencias/`.
3. `scripts/preflight_vm.sh` implementado em modo estritamente somente leitura, sanitizando segredos na saída e cobrindo as 7 pendências da VM.
4. Suíte de testes automatizados (`pytest`), criada e executada em paralelo pelo worker/subagente de testes, **100% verde** sem necessidade de Docker daemon ativo.
5. Decisões pré-Etapa 1 (`RF-11` a `RF-18`) formalmente fechadas e aprovadas, desbloqueando o início da Etapa 1 sem contradições.
6. `MAP.md`, `docs/MAP.md` e mapas secundários de `docs/versions/` atualizados e `REPORT.md` da Etapa 0 gerado exclusivamente com fatos verificados.

---

## 7. Lacunas e Informações Faltantes (Proibido Preencher com Suposições)

Os itens abaixo dependem de verificação na VM alvo ou de confirmação/aprovação explícita do usuário antes ou durante a execução da Etapa 0:

### (a) Informações de Ambiente da VM
1. **Rede Docker da Evolution e hostname (`RF-01`):** confirmar na VM via `docker network ls` e `docker inspect` o nome exato da rede (`evolutionapi_default` vs `evolution_default` — divergência entre L13 de `03-duvidas-em-aberto.md` e L40 de `02-proposta-etapas.md`) e o hostname `evolution_api`.
2. **`AUTHENTICATION_EXPOSE_IN_FETCH_INSTANCES` (`RF-02`):** confirmar nas variáveis de ambiente do container da Evolution na VM se está `true` ou `false`.
3. **Eventos de atualização de grupo na v2.3.7 (`RF-03`):** confirmar na instância real da VM (Evolution **v2.3.7**, enquanto `referencias/evolution-api/` está na **v2.3.8**) se `GROUPS_UPDATE` / `GROUP_UPDATE` chegam via webhook e se há diferenças pontuais de patch entre v2.3.7 e v2.3.8.
4. **Configuração atual do webhook `suporte_glpi` (`RF-04`):** confirmar `url`, `webhookByEvents`, `webhookBase64` e headers atuais da instância `suporte_glpi` na VM, e confirmar se no deploy devemos adaptar ou reconfigurar via `/webhook/set/suporte_glpi`.
5. **Plano de capacidade de disco (`RF-05`):** com `6,7 GB` livres reportados em `02-proposta-etapas.md` L44 (`6,9G` livres em `df -h` no workspace conforme `#9`), definir como o ambiente suportará arquivos de até `180 MB` com retenção de `100 dias` (expansão de disco/LVM, volume dedicado para `MEDIA_ROOT`, redução de teto/retenção ou limpeza por cota).
6. **Dados do servidor SMTP Zimbra (`RF-06`):** informar host, porta (ex.: `587` ou `465`) e política TLS/STARTTLS do Zimbra institucional para execução do teste de conectividade na VM (sem credenciais no repositório).
7. **Portas livres na VM (`RF-07`):** confirmar via `ss -tulnp` quais portas estão livres na VM para publicação de testes via IP enquanto o Chatwoot permanece ativo.
8. **Nome do container da Evolution na VM:** confirmar o nome exato do container Docker da Evolution na VM para uso em `docker inspect`.

### (b) Decisões de Git e Baseline do Repositório
9. **Inicialização Git e branch principal:** o repositório `/home/luan/whatsapp-inbox` ainda não possui Git inicializado (`#9`). Confirmar se devemos executar `git init` na Etapa 0 e qual deve ser o nome do branch principal (ex.: `main`).
10. **`.gitignore` para `referencias/`:** confirmar se `referencias/` (repositórios de terceiros somente leitura) deve ser adicionada ao `.gitignore`.
11. **Tratamento de `teste_ptt.b64`:** confirmar se o arquivo `teste_ptt.b64` na raiz (`24.596` bytes em Base64, conforme `MAP.md` L15) deve permanecer versionado como fixture de referência ou ser adicionado ao `.gitignore`.

### (c) Aprovações de Ajustes Arquiteturais Pré-Etapa 1
12. **Servidor ASGI único desde a Etapa 1 (`RF-14`):** escolher explicitamente entre **`uvicorn[standard]`** ou **`daphne`** para o serviço `backend` desde a Etapa 1 (`#7`, `#11`).
13. **Antecipação de `Team` e `TeamMembership` para a Etapa 2 (`RF-11`):** aprovar a antecipação dos models `Team` e `TeamMembership` (em `apps/accounts/`) e do endpoint `GET/POST /api/v1/teams/` para a Etapa 2 (`#7`, `#11`).
14. **Alocação de `WhatsAppInstance` e `AUTH_USER_MODEL` (`RF-12`, `RF-13`):** aprovar `WhatsAppInstance` em `apps/whatsapp/` (com `default_team` obrigatório e sem model `Inbox` separado) e `AUTH_USER_MODEL = "accounts.User"` antes da 1ª migração (`#7`, `#11`).
15. **Antecipação do scaffold frontend e OpenAPI (`RF-15`, `RF-16`):** aprovar a inclusão de `vue-i18n` (`pt-BR`), tokens de modo escuro (`darkMode: 'class'`) e `Vitest` já no scaffold da Etapa 1, bem como a ativação de `drf-spectacular` já na Etapa 2 (`#8`, `#11`).
16. **Ajuste de autenticação do webhook via `body.apikey` (`RF-17`):** aprovar que a validação por `body.apikey` na Etapa 3 valide o **token da instância** (`this.token`, conforme comportamento real da Evolution em `#9`/`#11`) — e não a `AUTHENTICATION_API_KEY` global — ou que se adote exclusivamente `webhook.headers`/`jwt_key` + restrição de rede Docker/IP.
17. **Estratégia de mitigação de RAM/disco para mídia até `180 MB` (`RF-18`):** aprovar as mitigações propostas para a Etapa 10 (URL interna no `sendMedia` para arquivos grandes evitando o limite `136mb` JSON e pico de RAM na Evolution, timeout HTTP estendido no download e limpeza preventiva por cota de disco além dos 100 dias) (`#9`, `#11`).
