# REPORT — v1 / Etapa 0: Pré-Voo Operacional na VM, Baseline do Repositório e Fechamento Arquitetural Pré-Etapa 1

**Versão:** `v1`  
**Etapa:** `etapa0`  
**Status:** Concluído (testes automatizados 100% verdes e pré-voo real na VM executado em modo somente leitura sem vazamento de segredos)  
**Baseado em:** [`SPEC.md`](SPEC.md) e [`DECISIONS.md`](DECISIONS.md)

---

## 1. Resumo do Que Foi Implementado

1. **Baseline Git e `.gitignore` (`RF-08`):**
   - Repositório inicializado com `git init -b main` na raiz `/home/luan/whatsapp-inbox` (sem commit automático).
   - Criado [`.gitignore`](../../../../.gitignore) protegendo segredos (`.env`, `.env.*` com exceção `!.env.example`, `*.pem`, `*.key`), caches/builds Python e Node (`__pycache__/`, `*.py[cod]`, `.pytest_cache/`, `.venv/`, `venv/`, `.coverage`, `htmlcov/`, `node_modules/`, `dist/`, `.vite/`), temporários de SO/editor (`.DS_Store`, `Thumbs.db`, `*.swp`, `*.swo`) e a pasta somente leitura `referencias/`, mantendo `teste_ptt.b64` versionado conforme aprovado.
2. **Script de Pré-Voo Somente Leitura (`RF-01`..`RF-07`, `RF-09`, `RNF-01`, `RNF-02`, `RNF-05`):**
   - Criado [`scripts/preflight_vm.sh`](../../../../scripts/preflight_vm.sh) (`chmod +x`, `#!/usr/bin/env bash`, `set -u` sem `set -e` global para degradação graciosa).
   - Suporte a variáveis de ambiente e aliases (`EVOLUTION_CONTAINER`/`EVOLUTION_CONTAINER_NAME`, `EVOLUTION_URL`/`EVOLUTION_BASE_URL`, `EVOLUTION_API_KEY`, `INSTANCE_NAME`/`EVOLUTION_INSTANCE_NAME` padrão `suporte_glpi`, `ZIMBRA_HOST`/`ZIMBRA_SMTP_HOST`, `ZIMBRA_PORT`/`ZIMBRA_SMTP_PORT`, `OUTPUT_FORMAT` padrão `text`) e flags CLI (`-h`/`--help`, `--format <text|json>`, `--evolution-container`, `--evolution-url`, `--instance`, `--zimbra-host`, `--zimbra-port`, `--use-container-apikey`), retornando exit code `2` para argumentos inválidos e `0` na conclusão dos 7 blocos.
   - Sanitização ativa via `mask_secret` (redação literal de `EVOLUTION_API_KEY` e da chave lida via `--use-container-apikey`, mascaramento de variáveis `KEY`/`TOKEN`/`PASSWORD`/`SECRET`/`PASS` e campos JSON `"apikey"`, `"token"`, `"authorization"`, `"x-api-key"`).
3. **Decisões Pré-Etapa 1 Consolidadas e Aprovadas (`RF-11`..`RF-18`):**
   - [`DECISIONS.md`](DECISIONS.md) atualizado para `Status: APROVADO`, com `D-01`..`D-08` marcados `[APROVADO]`, checklist §6 concluído e documentação das flags CLI + compatibilidade `unittest.TestCase`.
4. **Suíte Automatizada Paralela (`RF-10`, `RNF-04`):**
   - Criada pelo worker paralelo de testes (`@tester`) em `tests/etapa0/` utilizando `unittest.TestCase` (compatível com `python3 -m unittest` e `pytest`) e stubs determinísticos sem dependência de Docker daemon.

---

## 2. Arquivos Criados e Alterados

| Arquivo | Ação | Responsável |
|---|---|---|
| [`.gitignore`](../../../../.gitignore) | Criado | `coder` |
| [`scripts/preflight_vm.sh`](../../../../scripts/preflight_vm.sh) | Criado (`+x`) | `coder` |
| [`docs/versions/v1/etapa0/DECISIONS.md`](DECISIONS.md) | Atualizado (`APROVADO`, flags CLI, `unittest`) | `coder` |
| [`tests/etapa0/__init__.py`](../../../../tests/etapa0/__init__.py) | Criado | `tester` |
| [`tests/etapa0/test_preflight_script.py`](../../../../tests/etapa0/test_preflight_script.py) | Criado | `tester` |
| [`tests/etapa0/test_repo_baseline.py`](../../../../tests/etapa0/test_repo_baseline.py) | Criado | `tester` |
| [`tests/MAP.md`](../../../../tests/MAP.md) | Criado | `coder` |
| [`MAP.md`](../../../../MAP.md) | Atualizado | `coder` |
| [`docs/versions/v1/MAP.md`](../MAP.md) | Atualizado | `coder` |
| [`docs/versions/v1/etapa0/REPORT.md`](REPORT.md) | Criado | `coder` |

---

## 3. Resultados Reais da Execução na VM (`scripts/preflight_vm.sh`)

Evidências coletadas na VM (board `#29`, comando executado em modo estritamente somente leitura):

```bash
./scripts/preflight_vm.sh \
  --evolution-container evolution_api \
  --evolution-url http://127.0.0.1:8080 \
  --instance suporte_glpi \
  --use-container-apikey \
  --zimbra-host mailsmtp.manaus.am.gov.br \
  --zimbra-port 587
```

- **Resumo retornado:** `OK=5 WARN=2 SKIPPED=0 DOCKER_UNAVAILABLE=0` (exit code `0`).
- **Descoberta prévia de containers (`docker ps` / `docker inspect chatwoot-rails-1` sem segredos):** identificados `evolution_api` (`evoapicloud/evolution-api:v2.3.7-chatwoot-header-fix`, porta `8080`), `chatwoot-rails-1` (`chatwoot/chatwoot:v4.1.0`), `postgres_evolution` (`5432`), `redis_evolution` (`6379`) e variáveis SMTP `SMTP_ADDRESS=mailsmtp.manaus.am.gov.br`, `SMTP_PORT=587`, `SMTP_ENABLE_STARTTLS_AUTO=true`, `SMTP_DOMAIN=manaus.am.gov.br`.

| Bloco | Status na VM | Resultado Verificado (Sanitizado) |
|---|---|---|
| **`[1/7]` Rede Docker e Hostname (`RF-01`)** | `OK` | Rede Docker exata confirmada: **`evolutionapi_default`** (gateway `172.19.0.1`, IP `172.19.0.3`, aliases `evolution_api`, `evolution-api`). |
| **`[2/7]` Env Vars Auth/Webhook (`RF-02`)** | `OK` | `AUTHENTICATION_API_KEY=***REDACTED***`. Nenhuma `AUTHENTICATION_EXPOSE_IN_FETCH_INSTANCES` ou `WEBHOOK_*` definida explicitamente no env do container. |
| **`[3/7]` Eventos de Grupo (`RF-03`)** | `WARN` | `Eventos de grupo encontrados: []; todos eventos: []`. Confirma obrigatoriedade de fallback via `findGroupInfos` nas Etapas 4 e 12 (`D-06`/drift). |
| **`[4/7]` Webhook `suporte_glpi` (`RF-04`)** | `OK` | `{"enabled": null, "url": null, "webhookByEvents": null, "webhookBase64": null, "headers": null}` — webhook genérico da instância ainda não configurado (atualmente usa integração `ChatwootService`); será configurado via `/webhook/set/suporte_glpi` na Etapa 13. |
| **`[5/7]` Disco e Recursos Docker (`RF-05`)** | `WARN` | `/dev/mapper/ubuntu--vg-ubuntu--lv`: `38G` total, `29G` usado, **`6.8G` livres (`81%`)**. `docker system df`: Images `9.65GB` (`1.394GB` reclaimable), Build Cache `6.584GB` (**`4.694GB` reclaimable**). Alerta mantido frente a arquivos de até `180 MB` e retenção de `100 dias` (`D-08`). |
| **`[6/7]` SMTP Zimbra (`RF-06`)** | `OK` | `nc -vz -w 5 mailsmtp.manaus.am.gov.br 587` (`172.17.144.7`, `rc=0`) + `openssl s_client -starttls smtp` (`rc=0`, `Verify return code: 0 (ok)`, TLSv1.3, cert `*.manaus.am.gov.br`). |
| **`[7/7]` Portas TCP em Escuta (`RF-07`)** | `OK` | Portas em escuta na VM: `80`, `5432`, `6379`, `8080` (além de `3005` e `5434` observadas em `docker ps`). Portas `8000`, `8001`, `5173`, `8081` livres para homologação via IP. |

---

## 4. Testes Automatizados Executados

- **Validação de sintaxe (Fase A):** `bash -n scripts/preflight_vm.sh` → exit code `0`.
- **Suíte executada pelo worker `@tester` (board `#28`):**
  - Comando: `python3 -m unittest discover -s tests/etapa0 -v`
  - Resultado: **`Ran 10 tests in 6.419s` — `OK` (10/10 verdes)**:
    - `test_env_aliases_and_cli_flags`
    - `test_full_execution_text_and_json_modes`
    - `test_graceful_degradation_docker_unavailable_and_missing_vars`
    - `test_help_and_invalid_cli_arguments`
    - `test_secret_sanitization_no_leak_in_text_or_json`
    - `test_syntax_and_executable_permission`
    - `test_use_container_apikey_without_leaking_secret`
    - `test_git_initialized_on_main_branch`
    - `test_gitignore_rules_and_check_ignore`
    - `test_maps_and_etapa0_docs_integrity`
- **Reexecução final pós-atualização de mapas e `REPORT.md`:** solicitada a `@tester` após encerramento desta escrita para validação final antes da auditoria de `@verifier`.

---

## 5. Problemas Encontrados e Soluções Aplicadas

- **Ausência de `pytest`/`pip` no host base:** identificado durante a preparação da Fase A; resolvido adotando `unittest.TestCase` da biblioteca padrão do Python (`3.10.12`), mantendo compatibilidade direta com `python3 -m unittest` e com `pytest` nas próximas etapas (documentado em [`DECISIONS.md`](DECISIONS.md) §4).
- **Desvios de `DECISIONS.md`:** nenhum desvio não aprovado; as flags CLI adicionais (`--evolution-container`, `--evolution-url`, `--instance`, `--zimbra-host`, `--zimbra-port`, `--use-container-apikey`) e a compatibilidade `unittest.TestCase` foram incorporadas formalmente em [`DECISIONS.md`](DECISIONS.md) conforme instrução de aprovação.

---

## 6. Pendências para Próximas Etapas

1. **Etapa 1:** criar estrutura base (`backend/`, `frontend/`, `docker-compose.yml`, `.env.example`), usando `AUTH_USER_MODEL = "accounts.User"` (`D-03`), `uvicorn[standard]` + healthcheck PID no `celery_beat` (`D-04`), `vue-i18n`/`darkMode: 'class'`/`Vitest` (`D-05`), e conectar à rede Docker confirmada **`evolutionapi_default`** (`[1/7]`).
2. **Etapa 3 / Etapa 13:** manter validação de webhook alinhada à Evolution v2.3.7 (`D-07`) e configurar `/webhook/set/suporte_glpi` na Etapa 13 (`[4/7]`).
3. **Etapa 4 / Etapa 12:** manter sincronização de grupos via `findGroupInfos` (`[3/7]` sem eventos de grupo no webhook).
4. **Etapa 10 / Operação VM:** aplicar mitigações de RAM/disco (`D-08`) e avaliar limpeza de Build Cache Docker (`4.694GB` reclaimable) ou expansão de disco frente aos `6.8G` livres (`[5/7]`).

---

## 7. Confirmação de Atualização de Mapas (`AGENTS.md` §1.5)

- [`MAP.md`](../../../../MAP.md): atualizado com `.gitignore`, `scripts/`, `tests/` e referência a `tests/MAP.md`.
- [`tests/MAP.md`](../../../../tests/MAP.md): criado conforme regra `AGENTS.md` §1.3 (`tests/` contém subpasta `etapa0/`).
- [`docs/versions/v1/MAP.md`](../MAP.md): atualizado marcando `SPEC.md` (`Aprovado`), `DECISIONS.md` (`Aprovado`) e `REPORT.md` (`Concluído`).
