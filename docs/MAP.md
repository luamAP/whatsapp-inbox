# Mapa Secundário — `docs/`

Voltar ao mapa principal: [`../MAP.md`](../MAP.md)

> **Hierarquia de autoridade:** [`02-proposta-etapas.md`](02-proposta-etapas.md) e [`03-duvidas-em-aberto.md`](03-duvidas-em-aberto.md) representam a **fonte consolidada do MVP**. Os arquivos [`01-analise-chatwoot.md`](01-analise-chatwoot.md) e `analise/*` são análises técnicas anteriores e podem conter decisões superadas (*drift*) em relação ao plano consolidado.

---

## Arquivos na Raiz de `docs/`

| Arquivo | Linhas | Status | Conteúdo |
|---|---|---|---|
| [`02-proposta-etapas.md`](02-proposta-etapas.md) | 515 | **Fonte de Verdade MVP** | Plano incremental em 13 etapas (Etapas 1 a 13), tabela de decisões consolidadas, itens fora do MVP e 7 pendências de confirmação na VM. |
| [`03-duvidas-em-aberto.md`](03-duvidas-em-aberto.md) | 192 | **Fonte de Verdade MVP** | Levantamento de dúvidas técnicas/negócio e respostas consolidadas do usuário (infra/VM, Evolution API, Chatwoot, usuários/permissões, equipes/status, grupos/`@lid`, mídia, relatórios e frontend). |
| [`01-analise-chatwoot.md`](01-analise-chatwoot.md) | 117 | Referência Inicial | Visão consolidada do Chatwoot v4.1.0, o que cortar, o que manter/adaptar e resumo inicial da arquitetura alvo. |
| [`04-fluxo-implementacao.md`](04-fluxo-implementacao.md) | 142 | Governança / Processo | Fluxo visual completo (Mermaid: fluxograma, sequência UML e estados) do planejamento (`SPEC.md`/`DECISIONS.md`) à validação manual (`REPORT.md`). |

---

## Subpasta `docs/analise/` (3 arquivos, sem subpastas)

| Arquivo | Linhas | Status | Conteúdo |
|---|---|---|---|
| [`analise/backend.md`](analise/backend.md) | 243 | Referência Técnica | Análise de backend Chatwoot v4.1.0 → Django POO (entidades, classificação manter/adaptar/cortar, services, DRF, Celery e Channels). |
| [`analise/frontend.md`](analise/frontend.md) | 463 | Referência Técnica | Análise de frontend Chatwoot v4.1.0 → Vue 3 + Pinia + Vue Router + Tailwind + WebSocket e adaptações para WhatsApp/Evolution. |
| [`analise/whatsapp-evolution.md`](analise/whatsapp-evolution.md) | 648 | Referência Técnica | Análise técnica da Evolution API v2 (baseada no código `2.3.8`), webhooks, payloads reais, regras de grupos/`@lid`/`fromMe`/prevenção de loops e arquitetura POO em Python. |

---

## Subpasta `docs/versions/`

Armazena os documentos de implementação por versão e etapa no formato `docs/versions/v<N>/etapa<M>/` (`SPEC.md`, `DECISIONS.md` e `REPORT.md`):

- Mapa secundário: [`versions/MAP.md`](versions/MAP.md) (versão atual: [`versions/v1/MAP.md`](versions/v1/MAP.md)).
