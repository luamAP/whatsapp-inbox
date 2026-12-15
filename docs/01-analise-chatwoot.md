# 01 — Análise Consolidada do Chatwoot v4.1.0 e Arquitetura Alvo (`whatsapp-inbox`)

Este documento consolida as análises de **Backend** ([`analise/backend.md`](file:///home/luan/whatsapp-inbox/docs/analise/backend.md)), **WhatsApp / Evolution API v2** ([`analise/whatsapp-evolution.md`](file:///home/luan/whatsapp-inbox/docs/analise/whatsapp-evolution.md)) e **Frontend / Tempo Real** ([`analise/frontend.md`](file:///home/luan/whatsapp-inbox/docs/analise/frontend.md)), confrontadas com o código-fonte de referência do **Chatwoot v4.1.0** (`/home/luan/whatsapp-inbox/referencias/chatwoot-v4.1.0`) e da **Evolution API v2.3.8** (`/home/luan/whatsapp-inbox/referencias/evolution-api`).

---

## 1. Visão Consolidada do Chatwoot v4.1.0

O Chatwoot v4.1.0 é um monólito omnichannel multi-tenant construído para atender diversos canais simultâneos e recursos comerciais avançados.

### 1.1 Arquitetura Observada no Código de Referência

| Camada | Tecnologias e Padrões no Chatwoot v4.1.0 | Observações Relevantes |
|---|---|---|
| **Backend** | Ruby on Rails 7.0 (`ruby 3.3.3`), PostgreSQL (`pg_trgm`, `pgcrypto`, `pgvector`), Redis, Sidekiq, ActiveStorage, Pundit | Regras de negócio fortemente acopladas a callbacks ActiveRecord (`after_create_commit`, `after_update_commit`) e barramento Pub/Sub `wisper` (`SyncDispatcher` / `AsyncDispatcher`). |
| **Tempo Real** | ActionCable (`RoomChannel`), `ActionCableListener`, `ActionCableBroadcastJob`, `OnlineStatusTracker` (Redis) | Streams por usuário (`pubsub_token`) e por conta (`account_<id>`). `ActionCableBroadcastJob` recarrega a conversa do banco antes de emitir para evitar estados desatualizados por concorrência. |
| **Frontend** | Vue 3 (`^3.5.12`), Vite (`^5.4.17`), Vue Router (`~4.4.5`), Vuex (`~4.1.0`), Tailwind CSS (`^3.4.13`), `@rails/actioncable` | Coexistência de UI legada (Options API + SCSS) e componentes novos (`components-next/` em Composition API + Tailwind). Estado fragmentado em **51 módulos Vuex** e rotas acopladas ao prefixo `:accountId`. |
| **WhatsApp** | `Channel::Whatsapp` (apenas Meta Cloud API e 360Dialog) e `Channel::Api` | **Não** possui suporte nativo a Baileys/WhatsApp Web. A Evolution API v2 hoje conecta-se ao Chatwoot como uma ponte externa via `Channel::Api` (`ChatwootService` dentro da própria Evolution), usando `@figuro/chatwoot-sdk` e prefixo `WAID:` em `source_id`. |
| **Enterprise (`enterprise/`)** | Extensões via `prepend_mod_with` / `include_mod_with` | Inclui Captain (IA + embeddings `pgvector` + Firecrawl), SLAs, Custom Roles, Audit Logs e billing Stripe. |

### 1.2 Fluxos Centrais do Chatwoot Relevantes ao Domínio

1. **Entrada de mensagem (Inbound)**: Webhook → deduplicação via `source_id` + trava temporária em Redis → resolução/criação de `Contact` e `ContactInbox` → localização ou criação de `Conversation` → persistência de `Message` + download de `Attachment` → atualização de timestamps (`last_activity_at`, `waiting_since`) → broadcast WebSocket.
2. **Saída de mensagem (Outbound)**: Controller REST → builder cria `Message` (`outgoing`, `private: false` ou `true`) → pós-commit calcula `first_reply_created_at` / `ReportingEvent`, publica no WebSocket e enfileira `SendReplyJob` → `Base::SendOnChannelService` bloqueia envio externo caso `message.private?` (nota interna) ou `message.source_id.present?` (anti-loop).
3. **Atribuição e Equipes**: `Conversation` possui `assignee_id` e `team_id`; mudanças geram mensagens de `activity` na linha do tempo e eventos em tempo real.
4. **Relatórios**: `ReportingEvent` registra eventos desnormalizados (`first_response`, `reply_time`, `conversation_resolved`) com duração em segundos para agregação por período, atendente e equipe.

---

## 2. O Que Será CORTADO e Por Quê

O novo sistema (`whatsapp-inbox`) substitui a complexidade omnichannel/SaaS do Chatwoot por uma solução dedicada ao atendimento via **WhatsApp (Evolution API v2)**, seguindo estritamente o escopo do MVP:

| Categoria | Módulos / Funcionalidades Cortadas | Justificativa |
|---|---|---|
| **Outros Canais** | Facebook Pages, Instagram, Twitter, Telegram, Line, SMS/Twilio, Email (ActionMailbox/IMAP/SMTP), Web Widget, `Channel::Api` genérico | Escopo determina WhatsApp exclusivamente via Evolution API v2. Elimina OAuth de redes sociais, parsers MIME/IMAP, SDK de widget e polimorfismo de 10 canais. |
| **WhatsApp Oficial Meta & Gestão de Instância** | `Channel::Whatsapp` (Cloud API / 360Dialog), janela de 24h, templates HSM, criação de instância, QR Code (`/instance/create`, `/instance/connect`, `/instance/logout`), ponte `ChatwootService` da Evolution | O app usará uma instância Evolution API v2 **já existente e conectada** via integração direta REST + Webhook, sem janela de 24h nem fluxo de QR Code. |
| **Etiquetas (Labels)** | `Label`, `ActsAsTaggableOn`, `conversationLabels`, `contactLabels`, filtros e relatórios por label | **Explicitamente excluídas do escopo MVP.** |
| **Recursos Enterprise & SaaS** | Captain (IA/OpenAI/`pgvector`/Firecrawl), SLAs (`SlaPolicy`, `AppliedSla`), Custom Roles, Audit Logs, Billing/Stripe, `SuperAdmin`, `PlatformApp` | Produto focado em operação interna com apenas dois perfis (`admin` e `atendente`), sem cobrança SaaS nem IA/SLAs. |
| **Integrações e Bots** | Slack, Dialogflow, Dyte (vídeo), Linear, Shopify, Google Translate, Webhooks genéricos configuráveis, Dashboard Apps, `AgentBot` | Fora do escopo MVP; simplifica inclusive o fluxo de status `pending` (deixa de depender de bot ativo). |
| **Módulos Auxiliares Fora do MVP** | Help Center / Portal (`Article`, `Category`), Campanhas, CSAT, Macros, Automações (`AutomationRule`), Custom Attributes, Custom Views/Folders, status `snoozed`, `priority`, `ConversationParticipant` (watchers) | Reduz superfície de código, banco de dados e UI (de 51 módulos Vuex para ~10 stores Pinia enxutas). |
| **Infraestrutura Legada** | ActiveStorage (S3/GCS/Azure), `WootMessageEditor` (ProseMirror complexo), SCSS legado v3, multi-tenancy pesado se single-org (a confirmar) | Mídia será armazenada em **disco local (volume Docker)**; frontend será 100% Vue 3 Composition API + Tailwind CSS. |

---

## 3. O Que Será MANTIDO e ADAPTADO para o MVP

| Capacidade do MVP | Origem no Chatwoot v4.1.0 | Como Será Mantida / Adaptada no `whatsapp-inbox` |
|---|---|---|
| **Autenticação e Perfis (`Admin` x `Atendente`)** | `User`, `AccountUser` (`administrator`, `agent`), Pundit (`*Policy`) | **Adaptar** para Django `User` customizado com papel (`admin` / `agent`) e `BasePermission` no DRF + guards `meta.roles` no Vue Router. |
| **Caixa de Entrada Compartilhada** | `Inbox`, `ConversationFinder`, abas `Minhas` / `Não atribuídas` / `Todas` | **Adaptar** para operação de número único conectado via Evolution v2, mantendo filtros por atribuição, status, equipe e busca textual. |
| **Status da Conversa** | `Conversation#status` (`open`, `pending`, `resolved`) | **Manter** exclusivamente **Aberta (`open`)**, **Pendente (`pending`)** e **Resolvida (`resolved`)**, cortando `snoozed`. |
| **Atribuição a Atendente e Equipes/Setores** | `assignee_id`, `Team`, `TeamMember`, mensagens `activity` | **Manter** atribuição de atendente e equipe/setor na conversa, gerando registro de atividade na linha do tempo e evento WebSocket. |
| **Mensagens e Notas Internas** | `Message` (`incoming`, `outgoing`, `activity`, `private: true`) | **Manter** notas internas (`is_private=True`) com destaque visual âmbar na UI e bloqueio absoluto de envio para a Evolution API. Adaptar para exibir corretamente mensagens `fromMe: true` enviadas diretamente do celular. |
| **Mídia (Imagem, Áudio, Documento)** | `Attachment`, `AudioRecorder`, galeria e players de mídia | **Adaptar** substituindo ActiveStorage por armazenamento em **disco local (volume Docker)**, upload `multipart/form-data` no DRF e download/envio integrado à Evolution API v2 (`getBase64FromMediaMessage` / `webhookBase64` / `sendMedia` / `sendWhatsAppAudio`). |
| **Respostas Rápidas (`/`)** | `CannedResponse` (`short_code`, `content`) + autocomplete `/` | **Manter** cadastro e busca por `short_code` e conteúdo, acionado por `/` na caixa de resposta. |
| **Contatos e Grupos WhatsApp** | `Contact`, `ContactInbox` | **Adaptar** para suportar nativamente **grupos (`@g.us`)** como conversas dedicadas, armazenando metadados do grupo (`subject`, foto, participantes) e identificando o remetente (`participant` / `pushName`) em cada mensagem recebida, além de tratar JIDs `@s.whatsapp.net` e `@lid` (`remoteJidAlt` / `participantAlt`). |
| **Tempo Real (WebSocket)** | `RoomChannel`, `ActionCableListener`, `ReconnectService` | **Adaptar** de ActionCable para **Django Channels + Redis**, com protocolo JSON explícito, proteção por `updated_at` contra eventos fora de ordem, reconciliação de `echo_id` e ressincronização automática após queda. |
| **Relatórios e Métricas** | `ReportingEvent`, `V2::Reports` (visão geral, conversas, atendentes, equipes) | **Adaptar** mantendo eventos analíticos (`first_response`, `reply_time`, `conversation_resolved`) e agregações por período, atendente e equipe, restritos conforme matriz de permissão. |

---

## 4. Arquitetura Alvo Resumida

### 4.1 Stack e Topologia de Implantação

- **Backend**: Python + Django + Django REST Framework (DRF) + Django Channels (ASGI/Daphne ou Uvicorn) + Celery + Redis.
- **Banco de Dados**: PostgreSQL.
- **Mídia**: Disco local persistido via **volume Docker** (`MEDIA_ROOT`), servido de forma controlada pelo backend/Nginx.
- **Canal WhatsApp**: **Evolution API v2.x** (instância já existente e conectada), autenticada via header `apikey` fornecida por `.env`.
- **Frontend**: Vue 3 (`<script setup>`) + Vite + Pinia + Vue Router 4 + Tailwind CSS.
- **Infraestrutura**: Containers Docker orquestrados na mesma VM do ambiente atual, com **Nginx** atuando como proxy reverso (SPA estática, `/api/`, `/ws/`, `/webhooks/` e mídia).

### 4.2 Desenho Modular / POO no Backend

Em substituição aos callbacks implícitos do ActiveRecord + Wisper do Chatwoot, o backend adota **POO em blocos bem definidos** divididos em 7 apps Django:

1. **`core`**: modelo base abstrato (`TimeStampedModel`), classe abstrata `BaseService` (transação atômica + hooks `transaction.on_commit`), hierarquia de exceções de domínio (`DomainError`) e serviço de armazenamento local (`LocalMediaStorageService`).
2. **`accounts`**: `User` customizado (`admin` | `agent`), autenticação, `Team` e `TeamMembership`, serviços `AgentManagementService` e `TeamManagementService`, permissões DRF (`IsAdminUserRole`, `IsAgentOrAdmin`).
3. **`contacts`**: `Contact` (suportando contato individual `@s.whatsapp.net` / `@lid` e grupo `@g.us`), `GroupParticipant` (ou metadados estruturados), `ContactResolutionService` e `GroupSyncService`.
4. **`conversations`**: `Inbox` (configuração da instância única), `Conversation`, `Message` (`INCOMING`, `OUTGOING`, `ACTIVITY`, `is_private`, `external_id` único para `key.id`, `echo_id`, metadados de participante em grupo), `Attachment`, `CannedResponse`, e serviços explícitos (`ConversationFilterService`, `ConversationAssignmentService`, `ConversationStatusService`, `MessageOutboundService`, `MessageInboundService`, `CannedResponseService`).
5. **`whatsapp`**: pacote POO dedicado à Evolution API v2:
   - `EvolutionClient` + `EvolutionClientConfig` (chamadas HTTP com `apikey`, timeouts e exceções tipadas);
   - `JidResolver` (classificação `@g.us` / `@s.whatsapp.net` / `@lid` e uso de `remoteJidAlt`/`participantAlt`);
   - `WebhookAuthenticator`, `WebhookDispatcher` e hierarquia `BaseWebhookHandler` (`MessagesUpsertHandler`, `SendMessageHandler`, `MessagesUpdateHandler`, `MessagesDeleteHandler`, `ConnectionUpdateHandler`, `GroupsUpsertHandler`, `GroupUpdateHandler`, `GroupParticipantsUpdateHandler`, `ContactsHandler`);
   - `MediaMapper`, `MediaDownloaderService` (decodificação de `webhookBase64` ou `getBase64FromMediaMessage`), `MessageStatusMapper` (transição monotônica `ERROR`/`PENDING`/`SENT`/`DELIVERED`/`READ`) e tasks Celery assíncronas (`process_evolution_webhook_task`, `send_whatsapp_message_task`, `download_whatsapp_media_task`).
   - **Prevenção de duplicidade/loop**: índice `UNIQUE` em `Message.external_id` (`key.id`) + lock distribuído curto no Redis (`SET ... NX EX`) + reconciliação de mensagens `fromMe: true` (enviadas pelo painel vs enviadas pelo celular).
6. **`realtime`**: `InboxConsumer(AsyncJsonWebsocketConsumer)` e `RealtimeBroadcaster` usando Redis Channel Layer, emitindo payloads atualizados pós-commit (`message.created`, `message.updated`, `conversation.created`, `conversation.updated`, `conversation.status_changed`, `conversation.assigned`, `team.changed`, `conversation.read`, `presence.update`, `whatsapp.connection_update`).
7. **`reports`**: `ReportingEvent`, `ReportingEventRecorder` e serviços analíticos (`ReportOverviewService`, `AgentSummaryReportService`, `TeamSummaryReportService`).

### 4.3 Desenho Modular / POO no Frontend

- **Camada de Serviços HTTP POO (`src/services/http/`)**: classe base `ApiClient` (instância Axios, interceptors de autenticação/erro `ApiError` e upload `multipart/form-data`) herdada por `AuthService`, `ConversationService`, `MessageService`, `ContactService`, `TeamService`, `AgentService`, `CannedResponseService`, `ReportService` e `WhatsAppStatusService`.
- **Camada Tempo Real POO (`src/services/realtime/`)**: `WebSocketClient` (conexão Django Channels, reconexão exponencial com jitter, heartbeat de presença e registro de handlers) + `ReconnectSyncService` (sincronização de lacunas após reconexão).
- **Camada de Mídia POO (`src/services/media/`)**: `AudioRecorderService` (gravação de áudio no navegador) e `AudioAlertService` (notificações sonoras/favicon).
- **Camada de Estado (Pinia)**: ~10 stores enxutas e normalizadas (`auth`, `conversations`, `conversationStats`, `contacts`, `agents`, `teams`, `cannedResponses`, `typing`, `reports`, `ui`) com deduplicação por `echo_id`/`id` e descarte de eventos antigos por `updated_at`.
- **Camada de UI (`views/` + `components/`)**: layout responsivo em colunas focado no fluxo WhatsApp (suporte visual a grupos `@g.us` com nome/número do participante na bolha, mensagens `fromMe` enviadas pelo aparelho, abas `Responder` vs `Nota Interna`, gatilho `/` de respostas rápidas, envio/preview de imagem, áudio e documento).

### 4.4 Fluxo Ponta a Ponta Resumido

```text
[WhatsApp / Celular] ──► [Evolution API v2 (instância conectada)]
                                │                  ▲
                     Webhook (POST)          REST (apikey)
                                ▼                  │
[Nginx] ──► [Django WebhookAPIView] ──► [Celery Worker (Lock Redis + key.id único)]
                                                   │
                                      PostgreSQL + Volume Mídia Local
                                                   │
                                       Redis Channel Layer (pós-commit)
                                                   │
[Vue 3 + Pinia (SPA)] ◄──── WebSocket (Django Channels) ────┘
         │
         └────── REST API (DRF) ──► [Django Views / Services POO] ──► [Celery Outbound]
```

> **Nota:** Pontos de negócio, contratos específicos e parâmetros de ambiente que ainda exigem confirmação do usuário não foram assumidos por suposição e encontram-se consolidados em [`03-duvidas-em-aberto.md`](file:///home/luan/whatsapp-inbox/docs/03-duvidas-em-aberto.md).
