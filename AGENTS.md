---
description: Regras obrigatórias de governança por etapa, mapa de repositório, subagente paralelo de testes e política zero-suposições para o projeto whatsapp-inbox.
---

# Regras do Projeto (`whatsapp-inbox`)

Estas regras são obrigatórias para qualquer agente (principal, subagente ou worker de swarm) atuando em `/home/luan/whatsapp-inbox`.

---

## 1. Leitura e Manutenção do Mapa do Repositório

1. **Leitura obrigatória antes de agir:** antes de explorar arquivos, planejar ou codificar, leia primeiro [`MAP.md`](MAP.md) na raiz do repositório.
2. **Navegação por mapas secundários:** ao atuar em qualquer diretório que possua mapa secundário referenciado em `MAP.md` (ex.: `docs/MAP.md`, `referencias/MAP.md`), leia o mapa secundário correspondente antes de abrir arquivos internos.
3. **Critério de mapa secundário:** qualquer pasta com **mais de 5 arquivos** ou que possua **subpastas com conteúdo próprio** deve manter um `MAP.md` local, referenciado no `MAP.md` do diretório pai.
4. **Exceção de terceiros e harness (`referencias/` e `.agents/`):** a pasta `referencias/` é **estritamente somente leitura** e mapeada apenas em alto nível em [`referencias/MAP.md`](referencias/MAP.md) (nunca indexe arquivos individuais de código de terceiros). A pasta `.agents/` (customizações padrão de harness de IA) **não é mapeada** (não deve ser listada em `MAP.md` nem receber `MAP.md` locais).
5. **Atualização obrigatória e validação automatizada:** toda etapa que criar, mover, renomear ou remover arquivos ou pastas deve atualizar `MAP.md` e os `MAP.md` secundários afetados **antes** do encerramento da etapa (podendo usar `python3 scripts/update_maps.py --write` para sincronizar entradas preservando descrições manuais) e validar obrigatoriamente com `python3 scripts/update_maps.py --check` (exit code `0`).

---

## 2. Proibição de Lacunas e Invenção de Dados (Regra Zero-Suposições)

1. **Nunca invente dados:** é proibido inventar requisitos, regras de negócio, credenciais, URLs, nomes de rede Docker, portas, schemas, versões, contratos de API/WebSocket ou comportamentos não confirmados.
2. **Pergunte ao usuário sempre que faltar informação:** se houver lacuna, ambiguidade ou conflito entre documentos, **pare e pergunte explicitamente ao usuário**, listando exatamente quais informações estão faltando.
3. **Hierarquia de fonte de verdade** (em caso de conflito entre documentos):
   1. `docs/versions/v<N>/etapa<M>/DECISIONS.md` (após aprovação do usuário).
   2. `docs/02-proposta-etapas.md` e `docs/03-duvidas-em-aberto.md` (decisões consolidadas do MVP).
   3. `docs/01-analise-chatwoot.md` e `docs/analise/*` (referência técnica inicial — pode conter pontos superados em relação aos documentos consolidados).

---

## 3. Ciclo Obrigatório de Implementação por Etapa

### 3.1 Estrutura de Pastas por Versão e Etapa
- Toda documentação de etapa deve ficar em:
  `docs/versions/v<N>/etapa<M>/` (ex.: `docs/versions/v1/etapa1/`, `docs/versions/v1/etapa2/`, `docs/versions/v2/etapa1/`).
  *(Formato compacto derivado de `docs/versions/<numero>/etapas/etapa1/`, omitindo o nível redundante `etapas/` para manter caminhos curtos e legíveis.)*
- Se o número da versão (`v<N>`) ainda não tiver sido confirmado pelo usuário para o ciclo atual, **pergunte antes de criar a pasta**.
- Quando `docs/versions/` ou `docs/versions/v<N>/` passar a existir com subpastas, crie/atualize seu `MAP.md` secundário e referencie-o em [`docs/MAP.md`](docs/MAP.md).

### 3.2 Ordem Obrigatória dos Documentos e Execução

1. **`SPEC.md` (Levantamento de Requisitos):**
   - Objetivo e escopo da etapa (inclusões e exclusões explícitas).
   - Requisitos funcionais, não funcionais e critérios de aceite rastreáveis às fontes do projeto.
   - Interfaces e contratos esperados (models, endpoints REST, eventos WebSocket, UI, variáveis de ambiente).
   - Seção obrigatória **`Lacunas e Informações Faltantes`**: liste qualquer ponto não definido (nunca preencha com suposições).

2. **`DECISIONS.md` (Decisões Estratégicas e Base de Codificação):**
   - Elaborado a partir de `SPEC.md` após leitura e síntese de **todos** os documentos relevantes do projeto (consultados via `MAP.md` e mapas secundários, incluindo `SPEC.md`, `DECISIONS.md` e `REPORT.md` de etapas anteriores quando existirem).
   - Define exatamente o que será codificado: arquitetura, pastas/arquivos a criar ou alterar, classes/serviços/assinaturas, migrações/constraints, contratos de API/WS, mitigação de riscos/drifts, **plano de testes obrigatórios** e **divisão de propriedade de arquivos** (produção vs testes).
   - É a **única base de implementação** para o agente de codificação e para o subagente de testes. Se durante o código surgir decisão não coberta em `DECISIONS.md`, pare e consulte o usuário antes de alterar.

3. **Gate de Aprovação Humana (Obrigatório):**
   - Após gerar `SPEC.md` e `DECISIONS.md`, **sempre pause** e aguarde a aprovação explícita do usuário (além de respostas para eventuais lacunas) **antes** de escrever qualquer código de produção ou de teste.

4. **Execução em Paralelo — Codificação + Subagente de Testes (Obrigatório):**
   - Ao iniciar a codificação aprovada de uma etapa, **sempre execute um subagente separado em paralelo** ao fluxo de codificação, responsável por **gerar e executar os testes automatizados** (`pytest` no backend, `Vitest` no frontend quando aplicável, e validações de aceite) com base em `SPEC.md` e `DECISIONS.md`.
   - **Separação estrita de propriedade de arquivos (zero colisão):**
     - **Agente de codificação:** possui exclusivamente arquivos de produção, migrações, infraestrutura e configuração.
     - **Subagente de testes (paralelo):** possui exclusivamente arquivos de teste e fixtures (ex.: `tests/`, `*.spec.js`), escreve testes a partir de `SPEC.md` + `DECISIONS.md` em paralelo, executa as suítes assim que o código estiver pronto e reporta falhas com evidências. **Nunca edita código de produção** — reporta falhas para o agente de codificação corrigir e reexecuta até aprovação total.
   - Em sessões normais, acione o subagente de testes via `invoke_subagent`; em sessões `/swarm`, mantenha um worker dedicado de testes/verificação rodando em paralelo (usando `workspace:"share"` se houver escrita concorrente, integrando ao final).
   - Quando delegar codificação, testes ou atualização dos `MAP.md` para o **OpenCode CLI** (`opencode/muse-ember-1.1-free`), siga a skill `.agents/skills/opencode-cli-worker/SKILL.md`, mantendo a mesma separação estrita de posse de arquivos e executando verificação independente (suítes de testes, `update_maps.py --check` e `git status`) antes de encerrar a etapa.

5. **`REPORT.md` (Relatório de Encerramento da Etapa):**
   - Gerado somente após os testes do subagente estarem 100% verdes e os mapas atualizados.
   - Deve conter apenas fatos verificados: o que foi implementado, lista de arquivos criados/alterados, decisões efetivadas e eventuais desvios aprovados de `DECISIONS.md`, comandos e resultados reais dos testes executados pelo subagente, problemas encontrados e soluções aplicadas, pendências para próximas etapas e confirmação de atualização de `MAP.md` e submapas.

---

## 4. Comandos Entregues ao Usuário para Execução Manual

1. **Completos e fiéis à fonte:** ao sugerir comandos (ex.: management commands), copie-os do código ou do `REPORT.md` com **todos** os parâmetros obrigatórios (ex.: `create_initial_admin` exige `--email`, `--username` e `--password` para criar).
2. **Uma linha para código inline:** comandos com `python -c "..."` ou `manage.py shell -c "..."` devem ser entregues em **uma única linha** (quebras/indentação ao colar geram `IndentationError`).
3. **Sem segredos:** use placeholders (`"<SENHA_SEGURA>"`) e nunca peça para exibir valores de `.env`; para conferir variáveis, imprima apenas presença/tamanho (ex.: `bool(...)`, `len(...)`).
