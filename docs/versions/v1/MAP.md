# Mapa Secundário — `docs/versions/v1/`

Voltar ao mapa pai: [`../MAP.md`](../MAP.md)

---

## Etapas da Versão `v1`

### `etapa0/` — Pré-Voo Operacional na VM, Baseline e Fechamento Arquitetural Pré-Etapa 1

| Arquivo | Status | Conteúdo |
|---|---|---|
| [`etapa0/SPEC.md`](etapa0/SPEC.md) | Aprovado | Levantamento de requisitos (`RF-01`..`RF-18`, `RNF-01`..`RNF-05`), interfaces, critérios de aceite e 17 lacunas/aprovações. |
| [`etapa0/DECISIONS.md`](etapa0/DECISIONS.md) | Aprovado | Decisões técnicas de `scripts/preflight_vm.sh`, baseline Git/`.gitignore`, decisões arquiteturais pré-Etapa 1 (`D-01`..`D-08`), plano de testes e propriedade de arquivos. |
| [`etapa0/REPORT.md`](etapa0/REPORT.md) | Concluído | Relatório final verificado da Etapa 0 (testes `10/10` verdes e execução real sanitizada na VM). |

---

### `etapa1/` — Infraestrutura Docker, Projeto Base e Pipeline de Testes

| Arquivo | Status | Conteúdo |
|---|---|---|
| [`etapa1/SPEC.md`](etapa1/SPEC.md) | Aprovado | Levantamento de requisitos (`RF-01`..`RF-07`, `RNF-01`..`RNF-06`), contratos HTTP/POO/Frontend, critérios de aceite e 5 lacunas para decisão humana. |
| [`etapa1/DECISIONS.md`](etapa1/DECISIONS.md) | Aprovado | Base única de implementação (`docker-compose.yml`, `.env.example`, `backend/`, `frontend/`), plano de testes (`pytest` + `Vitest`), propriedade de arquivos e checklist do Gate (`AGENTS.md` §3.2.3). |
| [`etapa1/REPORT.md`](etapa1/REPORT.md) | Concluído | Relatório final verificado da Etapa 1 (6/6 containers `healthy`, `pytest` `17/17` verdes, `Vitest` `10/10` verdes e build Vite sem erros). |

---

### `etapa2/` — Autenticação JWT, Perfis (`Admin` x `Atendente`), Equipes, Zimbra SMTP, Disponibilidade e OpenAPI

| Arquivo | Status | Conteúdo |
|---|---|---|
| [`etapa2/SPEC.md`](etapa2/SPEC.md) | Aprovado | Requisitos revisados (`RF-01`..`RF-11`, `RNF-01`..`RNF-06`): login por `email` + `username` interno, inatividade no Redis, código OTP por e-mail, `TokenStorage`, RBAC fechado e 2 confirmações finais. |
| [`etapa2/DECISIONS.md`](etapa2/DECISIONS.md) | Aprovado | Base única de implementação (`accounts`, `core`, `frontend`), `SessionAwareJWTAuthentication`, `PasswordResetCode`, `TokenStorage`, `Team`/`TeamMembership` (`D-01`), `drf-spectacular` (`D-06`), plano de testes e Gate. |
| [`etapa2/REPORT.md`](etapa2/REPORT.md) | Concluído | Relatório final verificado da Etapa 2 (`6/6` containers `healthy`, `pytest` `47/47` verdes, `Vitest` `24/24` verdes, `npm run build` OK e instrução manual SMTP Zimbra). |
