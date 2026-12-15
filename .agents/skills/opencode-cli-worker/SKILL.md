---
name: opencode-cli-worker
description: >-
  Use this skill when delegating coding, test-writing, or MAP.md update tasks
  to the local OpenCode CLI (opencode v2.5.1+) with lightweight models such as
  opencode/muse-ember-1.1-free to save Gemini quota, followed by independent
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
   - Sempre tente `opencode --version` ou `opencode run ...` primeiro no sandbox (`BypassSandbox: false`) e, ao falhar com `command not found`, retente o **mesmo** comando com `BypassSandbox: true` e o **mesmo** `toolSummary`.
3. Modelo padrão validado: `opencode/muse-ember-1.1-free`.

## Fluxo Passo a Passo

### 1. Backup Preventivo (quando houver risco de alteração ampla)
Se o repositório ainda não tiver commit recente cobrindo os arquivos-alvo (especialmente `MAP.md`), copie os arquivos sensíveis para `<appDataDir>/brain/<conversation-id>/scratch/` antes de invocar o OpenCode.

### 2. Escrever o Prompt Estruturado em Arquivo (`scratch/`)
Salve o escopo fechado em `<appDataDir>/brain/<conversation-id>/scratch/<nome_prompt>.md`, contendo obrigatoriamente:
- Leitura obrigatória de `AGENTS.md`, `MAP.md` e do `DECISIONS.md` da etapa.
- **Posse exclusiva de arquivos** (produção **ou** testes, nunca misturar no mesmo worker se estiverem rodando em paralelo).
- **Atualização de mapas (`MAP.md`):** instrução explícita de que, ao criar, mover, renomear ou remover arquivos ou pastas na etapa, o OpenCode deve executar `python3 scripts/update_maps.py --write`, revisar/complementar as descrições dos itens novos ou alterados nos `MAP.md` afetados (preservando descrições manuais existentes e mantendo `referencias/MAP.md` intocado) e confirmar `python3 scripts/update_maps.py --check` com exit code `0`.
- **Proibições absolutas:** nunca ler/imprimir `.env`, nunca editar `AGENTS.md` nem `referencias/*`.
- Comandos de auto-validação que o próprio OpenCode deve rodar ao terminar.

### 3. Executar via `opencode run` em Modo Standalone
Execute com `--standalone --print-logs --log-level warn` (evita dependência do daemon de fundo e expõe erros em `stderr`), `--auto` e `--archived`:

```bash
opencode run \
  --standalone \
  --print-logs \
  --log-level warn \
  --model opencode/muse-ember-1.1-free \
  --auto \
  --archived \
  --file <appDataDir>/brain/<conversation-id>/scratch/<nome_prompt>.md \
  "Execute integralmente todas as tarefas descritas no arquivo anexado seguindo AGENTS.md e MAP.md. Ao final, apresente um resumo objetivo com comandos executados, arquivos criados/alterados e resultados reais."
```

- Defina `WaitMsBeforeAsync: 10000` e `NotificationTimeoutSeconds: 300`.
- Se continuar rodando após 300s, cheque `manage_task{Action:"status"}`; se estiver sem progresso há >2 minutos, cancele com `manage_task{Action:"kill"}` e inspecione os logs.

### 4. Verificação Independente Obrigatória (Antigravity)
Nunca aceite o relatório do OpenCode sem verificar diretamente:
1. **Testes da etapa:** rode `pytest` / `Vitest` / `unittest` aplicáveis.
2. **Integridade e atualização dos mapas (`MAP.md`):** rode `python3 scripts/update_maps.py --check` (deve retornar exit code `0`) e confira se as descrições adicionadas/atualizadas nos `MAP.md` refletem corretamente o que foi implementado ou alterado.
3. **Proteção de `referencias/` e segredos:** confirme via `git status -s` que `.env` e `referencias/` permanecem ignorados e que `referencias/MAP.md` não foi alterado.
4. **Revisão de escopo:** confirme que apenas os arquivos autorizados em `DECISIONS.md` foram criados ou editados.

## Armadilhas Conhecidas
- **Não omitir `--standalone`:** o modo conectado ao serviço de fundo pode travar silenciosamente em execuções não-interativas.
- **Modelos `-free`:** caso `opencode/muse-ember-1.1-free` falhe por indisponibilidade/rate-limit, verifique os modelos ativos com `opencode models` antes de escolher substituto.
