# 04 — Fluxo de Implementação por Etapa (`whatsapp-inbox`)

Este documento descreve o ciclo obrigatório de implementação de cada etapa em `docs/versions/v<N>/etapa<M>/`, desde o planejamento inicial até a validação manual final pelo usuário, consolidando as regras de [`AGENTS.md`](../AGENTS.md), [`MAP.md`](../MAP.md), [`02-proposta-etapas.md`](02-proposta-etapas.md) e [`scripts/update_maps.py`](../scripts/update_maps.py).

---

## 1. Artefatos Obrigatórios por Etapa (`docs/versions/v<N>/etapa<M>/`)

| Artefato | Papel | Quando é Criado | Gate / Regra |
|---|---|---|---|
| **`SPEC.md`** | Levantamento de requisitos (`RF`/`RNF`), escopo (inclusões e exclusões), contratos esperados, critérios de aceite e seção **`Lacunas e Informações Faltantes`**. | Início da etapa (Fase de Planejamento) | Proibido inventar dados; lacunas devem ser listadas para o usuário. |
| **`DECISIONS.md`** | Síntese estratégica de todos os docs aplicáveis, neutralização de *drifts*, árvore de arquivos, assinaturas, **plano de testes** e **divisão estrita de propriedade de arquivos**. | Após `SPEC.md` | **Gate de Aprovação Humana:** nenhuma linha de código ou teste é escrita antes da aprovação explícita. |
| **`REPORT.md`** | Registro estritamente factual do que foi implementado, arquivos criados/alterados, comandos e resultados reais dos testes, pendências e confirmação dos mapas. | Encerramento da etapa | Gerado somente após testes 100% verdes e `update_maps.py --check` com exit `0`. |

---

## 2. Fluxograma Completo da Etapa (`flowchart TD`)

```mermaid
flowchart TD
    A["1. Iniciar Etapa vN/etapaM"] --> B["2. Ler MAP.md, submapas e REPORT.md anterior"]
    B --> C["3. Gerar SPEC.md com requisitos e Lacunas"]
    C --> D{"Ha lacunas ou conflitos nos docs?"}
    D -- Sim --> E["Perguntar ao usuario sem supor dados"]
    E --> C
    D -- Nao --> F["4. Sintetizar DECISIONS.md e dividir posse de arquivos"]
    F --> G{"5. Gate de Aprovacao Humana"}
    G -- "Ajustes solicitados" --> C
    G -- Aprovado --> H["6. Execucao em Paralelo (Zero Colisao)"]
    H --> I["Agente de Codificacao: producao, infra e configs"]
    H --> J["Subagente de Testes: tests/ e *.spec.js"]
    I --> K["7. Executar pytest, Vitest e unittest"]
    J --> K
    K --> L{"Todos os testes 100% verdes?"}
    L -- Nao --> M["Subagente reporta falhas sem editar producao"]
    M --> I
    L -- Sim --> N["8. Rodar update_maps.py --write e refinar descricoes"]
    N --> O["9. Validar update_maps.py --check e git status"]
    O --> P["10. Gerar REPORT.md apenas com fatos verificados"]
    P --> Q{"11. Validacao Manual do Usuario na VM"}
    Q -- "Ajuste encontrado" --> I
    Q -- Aprovado --> R["Etapa Concluida: avancar para proxima etapa"]
```

---

## 3. Diagrama de Sequência UML (`sequenceDiagram`)

```mermaid
sequenceDiagram
    actor U as Usuario
    participant C as Coordenador (Antigravity)
    participant Dev as Codificacao (Swarm / OpenCode)
    participant QA as Subagente de Testes
    participant Repo as Repositorio e Mapas

    C->>Repo: Ler MAP.md, submapas e docs consolidados
    C->>Repo: Gerar docs/versions/vN/etapaM/SPEC.md
    alt Lacunas ou ambiguidades encontradas
        C-->>U: Perguntar informacoes faltantes
        U-->>C: Responder lacunas
    end
    C->>Repo: Sintetizar DECISIONS.md (arquitetura, testes, posse)
    C-->>U: Pausar no Gate de Aprovacao Humana
    U-->>C: Aprovar SPEC.md e DECISIONS.md

    par Execucao Paralela (Posse Disjunta)
        C->>Dev: Delegar producao, migrations e infra
        Dev->>Repo: Criar/editar arquivos de producao
    and
        C->>QA: Delegar testes automatizados
        QA->>Repo: Criar/editar arquivos em tests/ e *.spec.js
    end

    loop Ate 100% dos testes verdes
        QA->>Repo: Executar pytest / Vitest / unittest
        alt Falha em algum teste
            QA-->>Dev: Reportar evidencias (sem editar producao)
            Dev->>Repo: Corrigir codigo de producao
        end
    end

    C->>Repo: Rodar python3 scripts/update_maps.py --write e --check
    C->>Repo: Auditoria independente (git status, referencias/ intacta)
    C->>Repo: Gerar REPORT.md com evidencias reais
    C-->>U: Entregar resumo da etapa e solicitar validacao manual

    alt Ajuste na validacao manual
        U-->>C: Apontar ajuste esperado
        C->>Dev: Aplicar correcao e revalidar com QA
    else Validacao manual aprovada
        U-->>C: Autorizar inicio da proxima etapa
    end
```

---

## 4. Ciclo de Estados da Etapa (`stateDiagram-v2`)

```mermaid
stateDiagram-v2
    [*] --> LeituraMapas
    LeituraMapas --> Especificacao: Mapas carregados
    Especificacao --> Decisoes: Lacunas esclarecidas
    Decisoes --> GateHumano: DECISIONS.md pronto
    GateHumano --> Especificacao: Ajustes solicitados
    GateHumano --> ExecucaoParalela: Aprovado pelo usuario
    ExecucaoParalela --> ValidacaoAutomatizada: Codigo e testes prontos
    ValidacaoAutomatizada --> ExecucaoParalela: Testes falharam
    ValidacaoAutomatizada --> Relatorio: 100% verde e update_maps --check OK
    Relatorio --> ValidacaoManual: REPORT.md gerado
    ValidacaoManual --> ExecucaoParalela: Ajuste na validacao manual
    ValidacaoManual --> Concluida: Aprovado manualmente
    Concluida --> [*]
```

---

## 5. Detalhamento das Fases Operacionais

1. **Leitura de Contexto (`AGENTS.md` §1):** antes de planejar ou abrir arquivos internos, o agente lê [`MAP.md`](../MAP.md), os mapas secundários aplicáveis (como [`docs/MAP.md`](MAP.md)) e o `REPORT.md` da etapa anterior.
2. **Planejamento sem Suposições (`SPEC.md`):** requisitos rastreáveis às fontes de verdade (`02-proposta-etapas.md`, `03-duvidas-em-aberto.md`). Qualquer dado ausente vai para `Lacunas e Informações Faltantes`.
3. **Estratégia e Contratos (`DECISIONS.md`):** consolida arquitetura, nomes exatos de classes/endpoints/eventos, mitigação de riscos, plano de testes e tabela de posse exclusiva de arquivos (produção vs testes).
4. **Gate de Aprovação Humana (`AGENTS.md` §3.2.3):** pausa obrigatória antes de escrever código ou testes.
5. **Execução em Paralelo (`AGENTS.md` §3.2.4):** pode ocorrer por três mecanismos equivalentes, sempre mantendo separação estrita de posse de arquivos:
   - **`invoke_subagent`** em sessões normais.
   - **`/swarm`** com workers dedicados (`be-coder`, `fe-coder`, `tester`, `verifier`).
   - **Modo híbrido OpenCode CLI** (`opencode/muse-ember-1.1-free` via skill `opencode-cli-worker`) para codificação, testes e atualização inicial dos `MAP.md`, seguido de verificação independente no Antigravity.
6. **Sincronização de Mapas e Relatório (`AGENTS.md` §1.5 e §3.2.5):** rodar `python3 scripts/update_maps.py --write`, refinar descrições geradas para arquivos novos, confirmar `python3 scripts/update_maps.py --check` (`exit 0`, preservando `referencias/MAP.md` e ignorando `.agents/`) e gerar `REPORT.md` apenas com fatos e saídas reais.
7. **Validação Manual da Etapa:** última barreira antes de avançar para a próxima etapa.

---

## 6. Checklist de Validação Manual da Etapa (Usuário)

Antes de autorizar a etapa seguinte (`etapa<M+1>`), valide na VM:

- [ ] **Revisão do `REPORT.md`:** conferir decisões aplicadas, cobertura de testes e pendências registradas para as próximas etapas.
- [ ] **Saúde dos containers:** executar `docker compose ps` e confirmar que todos os serviços esperados estão `healthy`.
- [ ] **Teste manual funcional:** validar na prática os endpoints (`curl` / Swagger) e telas no navegador correspondentes ao escopo da etapa.
- [ ] **Higiene do Git e segredos:** conferir `git status -s` garantindo que `.env` e `referencias/` seguem ignorados e nenhum segredo real entrou no repositório.
- [ ] **Fechamento da etapa:** realizar o commit da etapa (se desejado) e autorizar o início da `etapa<M+1>`.
