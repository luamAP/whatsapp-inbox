---
name: opencode-cli-worker
description: >-
  Use this skill when delegating coding, test-writing, or MAP.md update tasks
  to the local OpenCode CLI (opencode v2.5.1+) with configurable models (such as
  an OpenAI subscription provider or lightweight models like
  opencode/muse-ember-1.1-free), either executed by the coordinator in foreground
  or handed off for manual execution by the user, followed by independent
  verification in Antigravity.
---

# OpenCode CLI Worker

Procedimento padrão para delegar execução operacional (codificação de produção,
escrita de testes e atualização dos `MAP.md` conforme as implementações e
alterações feitas) para o OpenCode CLI no repositório `/home/luan/whatsapp-inbox`,
mantendo planejamento, auditoria e governança no Antigravity.

## Pré-condições

1. `SPEC.md` e `DECISIONS.md` da etapa atual já devem estar aprovados pelo usuário (`AGENTS.md` §3.2.3).
2. O comando `opencode` fica em `/home/luan/.opencode/bin` e requer acesso de rede aos provedores:
   - Quando executado pelo Antigravity (Modo 1), sempre tente `opencode --version` ou `opencode run ...` primeiro no sandbox (`BypassSandbox: false`) e, ao falhar com `command not found`, retente o **mesmo** comando com `BypassSandbox: true` e o **mesmo** `toolSummary`.
3. **Modelo configurável:** use o modelo indicado pelo usuário (ex.: provedor OpenAI conectado à assinatura ou `opencode/muse-ember-1.1-free` como opção leve). Confira os modelos ativos com `opencode models` antes de executar.

## Fluxo Passo a Passo

### 1. Backup Preventivo (quando houver risco de alteração ampla)
Se o repositório ainda não tiver commit recente cobrindo os arquivos-alvo (especialmente `MAP.md`), copie os arquivos sensíveis para `<appDataDir>/brain/<conversation-id>/scratch/` antes de invocar o OpenCode.

### 2. Escrever o Prompt Estruturado em Arquivo (`scratch/`)
Salve o escopo fechado em `<appDataDir>/brain/<conversation-id>/scratch/<nome_prompt>.md` (um arquivo por papel quando houver execução paralela, ex.: `prompt_be_coder.md`, `prompt_fe_coder.md`, `prompt_tester.md`), contendo obrigatoriamente:
- Leitura obrigatória de `AGENTS.md`, `MAP.md` e do `DECISIONS.md` da etapa.
- **Posse exclusiva de arquivos** (produção **ou** testes, nunca misturar no mesmo worker se estiverem rodando em paralelo).
- **Atualização de mapas (`MAP.md`):** instrução explícita de que, ao criar, mover, renomear ou remover arquivos ou pastas na etapa, o OpenCode deve executar `python3 scripts/update_maps.py --write`, revisar/complementar as descrições dos itens novos ou alterados nos `MAP.md` afetados (preservando descrições manuais existentes e mantendo `referencias/MAP.md` intocado) e confirmar `python3 scripts/update_maps.py --check` com exit code `0`.
- **Proibições absolutas:** nunca ler/imprimir `.env`, nunca editar `AGENTS.md` nem `referencias/*`.
- Comandos de auto-validação que o próprio OpenCode deve rodar ao terminar.

### 3. Modos de Execução (Casos de Uso)

Escolha o modo conforme a solicitação do usuário:

#### Modo 1 — Execução pelo Coordinator (Antigravity em primeiro plano)
- **Exclusivo do agente principal / coordinator.** Nunca delegue `opencode run` para workers em segundo plano do `/swarm` (chamadas `BypassSandbox: true` expiram em ~60s sem chegar ao terminal do usuário).
- Em `/swarm`, se quiser usar OpenCode: cada worker escreve o prompt no **próprio** `<appDataDir>/brain/<worker-conversation-id>/scratch/` e posta o caminho no board; o **coordinator** executa `opencode run` em primeiro plano (onde o usuário pode aprovar ou marcar *"Always allow"*).
- Execute com `--standalone --print-logs --log-level warn`, `--auto` e `--archived`:

```bash
/home/luan/.opencode/bin/opencode run --standalone --print-logs --log-level warn --model <MODELO_ESCOLHIDO> --auto --archived --file <CAMINHO_ABSOLUTO_DO_PROMPT> "Execute integralmente todas as tarefas descritas no arquivo anexado seguindo AGENTS.md e MAP.md. Ao final, apresente um resumo objetivo com comandos executados, arquivos criados/alterados e resultados reais."
```

- Defina `WaitMsBeforeAsync: 10000` e `NotificationTimeoutSeconds: 300`.
- Se continuar rodando após 300s, cheque `manage_task{Action:"status"}`; se estiver sem progresso há >2 minutos, cancele com `manage_task{Action:"kill"}` e inspecione os logs.

#### Modo 2 — Handoff para Execução Manual pelo Usuário (ex.: assinatura OpenAI / economia de cota)
- O Antigravity **não** invoca `opencode` — gera os arquivos de prompt fechados por papel (`prompt_be_coder.md`, `prompt_fe_coder.md`, `prompt_tester.md`) em `<appDataDir>/brain/<conversation-id>/scratch/` com posse estritamente disjunta (`AGENTS.md` §3.2.4).
- Entrega ao usuário os comandos prontos em **uma única linha** por papel (conforme `AGENTS.md` §4), para execução manual no terminal (inclusive em paralelo em abas separadas):

```bash
opencode run --standalone --print-logs --log-level warn --model <MODELO_OPENAI_OU_OPENCODE> --auto --archived --file <CAMINHO_ABSOLUTO_DO_PROMPT> "Execute integralmente todas as tarefas descritas no arquivo anexado seguindo AGENTS.md e MAP.md."
```

- Pausa aguardando o usuário confirmar que concluiu a execução manual e, em seguida, executa a Seção 4 (**Verificação Independente**).

### 4. Verificação Independente Obrigatória (Antigravity)
Nunca aceite o relatório do OpenCode sem verificar diretamente:
1. **Validação Docker e suítes da etapa:** siga [`.agents/skills/docker-stage-validation/SKILL.md`](../docker-stage-validation/SKILL.md) (rebuild quando aplicável, `migrate`, `check`, `pytest`, `Vitest`, `npm run build`).
2. **Integridade e atualização dos mapas (`MAP.md`):** rode `python3 scripts/update_maps.py --check` (deve retornar exit code `0`) e confira se as descrições adicionadas/atualizadas nos `MAP.md` refletem corretamente o que foi implementado ou alterado.
3. **Proteção de `referencias/` e segredos:** confirme via `git status -s` que `.env` e `referencias/` permanecem ignorados e que `referencias/MAP.md` não foi alterado.
4. **Revisão de escopo:** confirme que apenas os arquivos autorizados em `DECISIONS.md` foram criados ou editados.

## Armadilhas Conhecidas
- **Não omitir `--standalone`:** o modo conectado ao serviço de fundo pode travar silenciosamente em execuções não-interativas.
- **Workers `/swarm` não executam `opencode`:** `BypassSandbox: true` expira em 60s em segundo plano, e cada worker só acessa o próprio `brain/<id>/scratch/` (nunca aponte `--file` para o `scratch/` de outro agente).
- **Cota / rate-limit no OpenCode:** se o modelo falhar por cota ou indisponibilidade (especialmente modelos `-free`), não insista em retentativas — verifique modelos ativos com `opencode models`, reporte ao usuário ou acione fallback direto para execução nativa no Antigravity mantendo a mesma posse disjunta de arquivos.
