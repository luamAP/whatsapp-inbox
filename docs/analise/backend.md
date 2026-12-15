# Análise de Backend — Chatwoot v4.1.0 vs. Novo Sistema (`whatsapp-inbox`)

Documento de análise técnica do backend do **Chatwoot v4.1.0** (`/home/luan/whatsapp-inbox/referencias/chatwoot-v4.1.0`) para fundamentar a construção do novo backend em **Python + Django + Django REST Framework + Django Channels + Redis + Celery**, com banco **PostgreSQL**, armazenamento de mídia em **disco local (volume Docker)** e canal **WhatsApp exclusivamente via Evolution API v2.x** (instância já existente e conectada).

---

## 1. Visão Arquitetural do Chatwoot v4.1.0

O backend do Chatwoot v4.1.0 é um monólito **Ruby on Rails 7.0** (`ruby 3.3.3`) orientado a eventos internos, com **PostgreSQL** (incluindo extensões `pg_trgm`, `pgcrypto`, `pg_stat_statements` e `vector`/pgvector), **Redis**, **Sidekiq** (+ `sidekiq-cron`), **ActionCable** (WebSockets), **ActiveStorage** e **Pundit** para autorização.

### 1.1 Análise das camadas inspecionadas

| Camada (`chatwoot-v4.1.0`) | Papel observado no código | Principais arquivos/padrões inspecionados |
|---|---|---|
| `app/models` | Modelos ActiveRecord com validações, enums, scopes, callbacks transacionais (`after_create_commit`, `after_update_commit`) e *concerns* (`AssignmentHandler`, `AutoAssignmentHandler`, `ActivityMessageHandler`, `Channelable`, `Pubsubable`). Uso de triggers PostgreSQL no `db/schema.rb` para `display_id` sequencial por conta (`conv_dpid_seq_<id>`, `camp_dpid_seq_<id>`). | `account.rb`, `user.rb`, `account_user.rb`, `inbox.rb`, `contact.rb`, `contact_inbox.rb`, `conversation.rb`, `message.rb`, `attachment.rb`, `team.rb`, `canned_response.rb`, `note.rb`, `reporting_event.rb`, `channel/whatsapp.rb`, `channel/api.rb`, `label.rb`, `macro.rb`, `automation_rule.rb`, `working_hour.rb`, `csat_survey_response.rb`, `webhook.rb`, `agent_bot.rb` |
| `app/controllers` | Endpoints REST versionados (`/api/v1/accounts/:account_id/...` para operação e `/api/v2/accounts/:account_id/...` para relatórios e métricas), além de rotas públicas (`/public/api/v1/...`), widget (`/api/v1/widget/...`), platform (`/platform/api/v1/...`), webhooks de canais (`/webhooks/...`) e `super_admin`. Autenticação via `DeviseTokenAuth` ou header `api_access_token`. | `api/base_controller.rb`, `api/v1/accounts/base_controller.rb`, `conversations_controller.rb`, `conversations/messages_controller.rb`, `conversations/assignments_controller.rb`, `conversations/participants_controller.rb`, `contacts_controller.rb`, `contacts/notes_controller.rb`, `teams_controller.rb`, `team_members_controller.rb`, `inbox_members_controller.rb`, `canned_responses_controller.rb`, `agents_controller.rb`, `upload_controller.rb`, `api/v2/accounts/reports_controller.rb`, `summary_reports_controller.rb` |
| `app/services` | Objetos de serviço orientados a ação (`perform`) para regras de negócio que envolvem múltiplos modelos ou integração externa: envio/recebimento de canais, filtro de permissões, auto-atribuição round-robin, status de digitação, hooks de templates. | `base/send_on_channel_service.rb`, `whatsapp/incoming_message_base_service.rb`, `whatsapp/send_on_whatsapp_service.rb`, `conversations/permission_filter_service.rb`, `conversations/typing_status_manager.rb`, `auto_assignment/agent_assignment_service.rb`, `auto_assignment/inbox_round_robin_service.rb`, `message_templates/hook_execution_service.rb` |
| `app/builders` | Classes especializadas na criação/agregação estruturada de entidades e relatórios (`pattr_initialize` + `perform`/`build`). | `conversation_builder.rb`, `messages/message_builder.rb`, `contact_inbox_builder.rb`, `agent_builder.rb`, `v2/reports/conversations/metric_builder.rb`, `v2/reports/conversations/report_builder.rb`, `v2/reports/base_summary_builder.rb`, `v2/reports/agent_summary_builder.rb`, `v2/reports/team_summary_builder.rb` |
| `app/jobs` | Filas Sidekiq (`critical`, `high`, `scheduled_jobs`, etc.) para envio externo, despacho assíncrono de eventos, broadcast ActionCable e rotinas agendadas (`config/schedule.yml`). | `send_reply_job.rb`, `action_cable_broadcast_job.rb`, `event_dispatcher_job.rb`, `trigger_scheduled_items_job.rb`, `account/conversations_resolution_scheduler_job.rb` |
| `app/listeners` (+ `app/dispatchers`) | Arquitetura Pub/Sub baseada na gem `wisper` (`lib/events/types.rb`). `SyncDispatcher` dispara `ActionCableListener` e `AgentBotListener` de forma síncrona (enfileirando `ActionCableBroadcastJob`); `AsyncDispatcher` enfileira `EventDispatcherJob` para `ReportingEventListener`, `NotificationListener`, `WebhookListener`, `AutomationRuleListener`, `HookListener`, `CampaignListener`, `CsatSurveyListener`, `ParticipationListener`, `InstallationWebhookListener`. | `async_dispatcher.rb`, `sync_dispatcher.rb`, `action_cable_listener.rb`, `reporting_event_listener.rb`, `notification_listener.rb`, `webhook_listener.rb`, `automation_rule_listener.rb`, `hook_listener.rb` |
| `app/policies` | Autorização baseada em Pundit (`ApplicationPolicy`), verificando principalmente `@account_user.administrator?` vs acesso de `agent` e escopo de caixas (`InboxPolicy::Scope`). | `application_policy.rb`, `account_policy.rb`, `conversation_policy.rb`, `inbox_policy.rb`, `contact_policy.rb`, `team_policy.rb`, `user_policy.rb`, `report_policy.rb` |
| `enterprise/` | Extensões comerciais acopladas via `prepend_mod_with` / `include_mod_with`: assistente de IA **Captain**, **SLAs**, **Custom Roles** (permissões granulares por conversa/contato/relatório), billing **Stripe**, crawling **Firecrawl** e marcação de exclusão de conta. | `enterprise/app/models/sla_policy.rb`, `applied_sla.rb`, `custom_role.rb`, `captain/assistant.rb`, `enterprise/app/models/enterprise/account.rb`, `enterprise/app/services/enterprise/conversations/permission_filter_service.rb`, `enterprise/app/dispatchers/enterprise/async_dispatcher.rb` |

> **Observação sobre tempo real (`app/channels/room_channel.rb`):** O cliente conecta ao ActionCable informando `pubsub_token`, `user_id` e `account_id`. O canal inscreve o agente no stream individual (`pubsub_token`) e no stream da conta (`account_<id>`), atualiza presença no Redis (`OnlineStatusTracker`) e devolve o evento `presence.update`. Eventos de mensagem e conversa são enviados via `ActionCableBroadcastJob`, que para atualizações de conversa (`CONVERSATION_READ`, `CONVERSATION_UPDATED`, `TEAM_CHANGED`, `ASSIGNEE_CHANGED`, `CONVERSATION_STATUS_CHANGED`) recarrega o estado mais recente do banco antes de transmitir, evitando inconsistência por eventos fora de ordem.

---

## 2. Principais Entidades e Fluxos do Chatwoot v4.1.0

### 2.1 Entidades principais (Core)

1. **`Account`**: Unidade de multi-tenancy (`name`, `locale`, `auto_resolve_duration`, `feature_flags`, `limits`, `status`). Centraliza todos os demais registros via `account_id`.
2. **`User` e `AccountUser`**: `User` representa a pessoa autenticável (`email`, `name`, `display_name`, `pubsub_token`, `availability`, `ui_settings`, `message_signature`). `AccountUser` vincula `User` à `Account` com `role` (`agent: 0`, `administrator: 1`), `availability` (`online: 0`, `offline: 1`, `busy: 2`), `auto_offline` e `custom_role_id` (Enterprise).
3. **`Inbox` e `InboxMember`**: `Inbox` representa um ponto de entrada conectado polimorficamente a um `channel` (`Channel::Whatsapp`, `Channel::WebWidget`, `Channel::Email`, etc.). Possui configurações de auto-atribuição, saudação, horário comercial e `lock_to_single_conversation`. `InboxMember` define quais `User` têm acesso àquela caixa (administradores veem todas as caixas em `User#assigned_inboxes`).
4. **`Contact` e `ContactInbox`**: `Contact` armazena o contato final (`name`, `email`, `phone_number`, `identifier`, `contact_type`, `blocked`, `additional_attributes`, `custom_attributes`, `last_activity_at`). `ContactInbox` vincula `Contact` a uma `Inbox` usando `source_id` (chave única por `(inbox_id, source_id)` usada para mapear o identificador externo no canal, como número WhatsApp).
5. **`Team` e `TeamMember`**: `Team` representa equipes/setores (`name`, `description`, `allow_auto_assign`). `TeamMember` é a tabela N:N com `User`.
6. **`Conversation`**: Entidade central do atendimento (`display_id` sequencial por conta, `uuid`, `status`: `open: 0`, `resolved: 1`, `pending: 2`, `snoozed: 3`, `priority`, `assignee_id`, `team_id`, `contact_id`, `contact_inbox_id`, `inbox_id`, `agent_last_seen_at`, `assignee_last_seen_at`, `contact_last_seen_at`, `first_reply_created_at`, `waiting_since`, `last_activity_at`).
7. **`Message` e `Attachment`**: `Message` armazena `content`, `message_type` (`incoming: 0`, `outgoing: 1`, `activity: 2`, `template: 3`), `private` (`boolean`, marca **notas internas** dentro da conversa), `status` (`sent: 0`, `delivered: 1`, `read: 2`, `failed: 3`), `content_type` (`text`, `input_csat`, etc.), `source_id` (ID externo no canal), `sender` polimórfico (`User`, `Contact`, `AgentBot`), `content_attributes` (JSON com `in_reply_to`, `deleted`, `external_error`, etc.) e `echo_id` (identificador temporário para reconciliação otimista no frontend). `Attachment` vincula arquivos (`file_type`: `image`, `audio`, `video`, `file`, `location`, `contact`, etc.) ao ActiveStorage (`active_storage_blobs` / `active_storage_attachments`).
8. **`Note`**: Notas fixadas diretamente no cadastro do `Contact` (tabela `notes`, separada das mensagens `private: true` da conversa).
9. **`CannedResponse`**: Respostas rápidas (`short_code`, `content`) escopadas por conta, com ordenação por relevância (`order_by_search`).
10. **`ReportingEvent`**: Tabela desnormalizada de eventos analíticos (`name`: `first_response`, `reply_time`, `conversation_resolved`, `conversation_bot_handoff`, `conversation_bot_resolved`; `value` em segundos; `value_in_business_hours`; `event_start_time`; `event_end_time`; `user_id`; `inbox_id`; `conversation_id`).

### 2.2 Fluxos principais no Chatwoot v4.1.0

1. **Entrada de mensagem externa (Inbound):**
   Webhook do canal → serviço específico (ex.: `Whatsapp::IncomingMessageBaseService`) → deduplicação via `source_id` e trava temporária em Redis → resolução/criação de `Contact` e `ContactInbox` → busca de conversa aberta/não resolvida (ou última se `lock_to_single_conversation`) ou criação de nova `Conversation` → criação de `Message` (`incoming`) + download e anexo de mídia em `Attachment` → callbacks de `Message` reabrem conversa se `resolved`/`snoozed`, atualizam `last_activity_at` e `waiting_since`, e disparam `MESSAGE_CREATED` (e `CONVERSATION_CREATED`/`CONVERSATION_STATUS_CHANGED` se aplicável).
2. **Saída de mensagem do atendente (Outbound):**
   `Api::V1::Accounts::Conversations::MessagesController#create` → `Messages::MessageBuilder` cria `Message` (`outgoing`, `private: false` ou `true`) com anexos → callback `after_create_commit`:
   - Atualiza `first_reply_created_at` e limpa `waiting_since` se for `valid_first_reply?` (disparando `FIRST_REPLY_CREATED` ou `REPLY_CREATED` para `ReportingEventListener`);
   - Dispara `MESSAGE_CREATED` → `ActionCableListener` envia via WebSocket para membros da caixa (excluindo contatos se `private: true`);
   - Enfileira `SendReplyJob` (com atraso de 2s quando há anexos para garantir upload do ActiveStorage) → `Base::SendOnChannelService` valida que NÃO é `private?` nem originada do canal (`source_id.present?`) para evitar loop, e envia pela API externa do canal, gravando o `source_id` retornado.
3. **Atribuição a atendente e equipe/setor:**
   `AssignmentsController#create` atualiza `assignee_id` ou `team_id` na `Conversation`. O concern `AssignmentHandler` valida em `before_save` se o `assignee` pertence à `team` (limpando `assignee_id` caso não pertença e podendo auto-atribuir se `team.allow_auto_assign`). Após commit, cria mensagem de `activity` (`ActivityMessageJob`) e dispara `ASSIGNEE_CHANGED` / `TEAM_CHANGED` para `ActionCableListener` e `NotificationListener`.
4. **Mudança de status e métricas:**
   `ConversationsController#toggle_status` altera `status` (`open`, `pending`, `resolved`, `snoozed`). O callback `execute_after_update_commit_callbacks` dispara `CONVERSATION_STATUS_CHANGED` e `CONVERSATION_RESOLVED`/`CONVERSATION_OPENED`, gera mensagem de `activity`, e `ReportingEventListener` grava `ReportingEvent` (`conversation_resolved`) com o tempo total entre `created_at` e `updated_at`.
5. **Relatórios (`Api::V2::Accounts::ReportsController` e `SummaryReportsController`):**
   Leitura combinada de `conversations`, `messages` e `reporting_events` via `MetricBuilder`, `ReportBuilder`, `AgentSummaryBuilder`, `TeamSummaryBuilder`, com suporte a comparação com período anterior e exportação CSV.

---

## 3. Classificação Explícita: MANTER, ADAPTAR ou CORTAR

Classificação considerando estritamente as decisões do projeto e o escopo MVP definido.

### 3.1 Canais de Atendimento

| Módulo / Canal no Chatwoot | Decisão | Justificativa |
|---|---|---|
| **WhatsApp (`Channel::Whatsapp` — Meta Cloud / 360dialog)** | **ADAPTAR** | O escopo exige WhatsApp exclusivamente via **Evolution API v2.x** usando instância já existente e conectada (sem fluxo de criação de instância/QR Code nem provedores 360dialog/Meta Cloud). Mantém-se o conceito de `source_id`, deduplicação por ID externo (`key.id`), download/envio de mídia e envio assíncrono via worker, adaptando para os payloads e suporte a grupos (`@g.us`) da Evolution v2. |
| **Facebook Pages (`Channel::FacebookPage`)** | **CORTAR** | Explicitamente excluído do escopo MVP ("Cortar Instagram, Facebook e demais redes/canais"). Remove gems `facebook-messenger` e `koala`. |
| **Instagram (`Channel::Instagram` e vínculo FB)** | **CORTAR** | Explicitamente excluído do escopo MVP. Remove rotas OAuth, webhooks e jobs de Instagram. |
| **Twitter (`Channel::TwitterProfile`)** | **CORTAR** | Fora do escopo (já marcado como `deprecated` no `features.yml` do Chatwoot). Remove gem `twitty`. |
| **Telegram (`Channel::Telegram` / `TelegramBot`)** | **CORTAR** | Fora do escopo; app foca apenas em WhatsApp via Evolution v2. |
| **Line (`Channel::Line`)** | **CORTAR** | Fora do escopo. Remove gem `line-bot-api`. |
| **SMS (`Channel::Sms` e `Channel::TwilioSms`)** | **CORTAR** | Fora do escopo. Remove gem `twilio-ruby` e provedores Bandwidth/Twilio. |
| **Email (`Channel::Email`, ActionMailbox, IMAP/SMTP)** | **CORTAR** | Fora do escopo de atendimento omnichannel; reduz drasticamente complexidade (IMAP polling, parsing HTML/MIME, `email_reply_trimmer`, `gmail_xoauth`). |
| **Web Widget (`Channel::WebWidget`)** | **CORTAR** | Fora do escopo; não há chat embutido em site, SDK JS nem fluxo de `pre_chat_form`/`email_collect`. |
| **Canal API (`Channel::Api`)** | **CORTAR** | Fora do escopo como canal genérico para terceiros (a integração Evolution API será um módulo nativo dedicado no backend, e não um canal API genérico). |

### 3.2 Integrações e Bots (`config/integration/apps.yml`, `AgentBot`, `Webhook`)

| Módulo / Integração | Decisão | Justificativa |
|---|---|---|
| **Slack** | **CORTAR** | Fora do escopo MVP; remove gem `slack-ruby-client`, OAuth e sync de threads. |
| **Dialogflow** | **CORTAR** | Fora do escopo MVP; remove `google-cloud-dialogflow-v2`, `grpc` e lógica de `pending` automático por bot (`active_bot?`). |
| **Dyte** | **CORTAR** | Fora do escopo (chamadas de vídeo no widget/conversa). |
| **Linear** | **CORTAR** | Fora do escopo (gestão de issues externa). |
| **Shopify** | **CORTAR** | Fora do escopo (e-commerce). |
| **OpenAI (`Integrations::Hook` / sugestões)** | **CORTAR** | Fora do escopo MVP (sem recursos de IA). |
| **Google Translate** | **CORTAR** | Fora do escopo MVP (`MessagesController#translate`). |
| **Webhooks de saída (`Webhook` / `WebhookListener`)** | **CORTAR** | Não solicitado no MVP; o sistema recebe webhooks da Evolution API, não precisa expor motor genérico de webhooks configuráveis por usuário no MVP. |
| **Dashboard Apps (`DashboardApp`)** | **CORTAR** | Iframes externos na barra lateral não fazem parte do MVP. |
| **Agent Bots (`AgentBot`, `AgentBotInbox`, `AgentBotListener`)** | **CORTAR** | Não há bots no MVP; simplifica o fluxo de status `pending` (que passa a ser status manual de atendimento pendente pelo atendente, sem depender de `active_bot?`). |

### 3.3 Recursos Enterprise (`enterprise/`)

| Módulo Enterprise | Decisão | Justificativa |
|---|---|---|
| **Captain / IA (`Captain::Assistant`, `Captain::Document`, `Captain::AssistantResponse`, `pgvector`)** | **CORTAR** | Fora do escopo MVP; elimina dependência de `pgvector`, `neighbor`, `ruby-openai`, `Firecrawl` e jobs de embeddings. |
| **SLA (`SlaPolicy`, `AppliedSla`, `SlaEvent`)** | **CORTAR** | Fora do escopo MVP. |
| **Custom Roles (`CustomRole`, `Enterprise::Conversations::PermissionFilterService`)** | **CORTAR** | Escopo define apenas dois perfis claros: **admin x atendente** (`administrator` x `agent`). Caso haja restrição de visibilidade para atendente, será tratada diretamente na camada de permissões/querysets (ver Dúvidas). |
| **Audit Logs (`Audited`, tabela `audits`)** | **CORTAR** | Não solicitado no MVP (mensagens de atividade na conversa já registram mudanças de status/atribuição/equipe). |
| **Billing / Stripe / Limites de plano (`Enterprise::Api::V1::AccountsController`)** | **CORTAR** | Produto interno/dedicado sem cobrança SaaS. |

### 3.4 Funcionalidades Core e Auxiliares do Chatwoot

| Funcionalidade / Módulo | Decisão | Justificativa |
|---|---|---|
| **Autenticação e Perfis (`User`, `AccountUser` — Admin x Atendente)** | **ADAPTAR** | **MANTER** o conceito de dois papéis (`admin` e `agent`), **ADAPTAR** `DeviseTokenAuth` para autenticação nativa Django/DRF (sem confirmação OAuth Google, sem multi-conta complexa se for single-org — ver Dúvidas). |
| **Multi-tenancy (`Account`, `SuperAdmin`, `PlatformApp`) vs Single-org** | **ADAPTAR** | O MVP trata de uma caixa de entrada compartilhada de WhatsApp via instância Evolution já existente. Recomenda-se **ADAPTAR** removendo `SuperAdmin` e `PlatformApp`, simplificando para operação focada (ou mantendo entidade `Organization`/`Workspace` leve caso haja dúvida sobre multi-organização — registrado em Dúvidas). |
| **Caixa de entrada compartilhada (`Inbox` + `InboxMember`)** | **ADAPTAR** | **MANTER** a ideia de caixa compartilhada com acesso dos atendentes, **CORTAR** polimorfismo de 10 tipos de canais e configurações de widget/email (`enable_email_collect`, `portal_id`, etc.). |
| **Conversas e Status (`Conversation`: `open`, `pending`, `resolved`)** | **ADAPTAR** | **MANTER** `open`, `pending`, `resolved`, `display_id` amigável, contadores (`mine`, `unassigned`, `assigned`, `all`), `last_activity_at`, `first_reply_created_at`, `waiting_since`. **CORTAR** status `snoozed` (não está no escopo "aberta/pendente/resolvida"), `campaign_id`, `sla_policy_id`, `cached_label_list` e `priority` (não mencionado no MVP). |
| **Atribuição a atendente (`assignee_id`)** | **MANTER** | Funcionalidade central do MVP; manter registro de atividade na linha do tempo e atualização em tempo real via WebSocket. |
| **Equipes / Setores (`Team`, `TeamMember`)** | **MANTER** | Funcionalidade central do MVP (`team_id` na conversa, CRUD de equipes/membros por admin, filtro por equipe). Regra de limpar `assignee` incompatível com a equipe ou auto-assign fica condicionada às Dúvidas. |
| **Mensagens e Notas Internas (`Message`: `incoming`, `outgoing`, `activity`, `private`)** | **ADAPTAR** | **MANTER** tipos `incoming`, `outgoing`, `activity` e flag `private` para notas internas na conversa (nunca enviadas ao WhatsApp!). **CORTAR** `message_type: template`, `content_type` de formulários web (`input_email`, `cards`, `form`, `input_csat`, `article`), `sentiment` e `translations`. |
| **Mídia (imagem, áudio, documento) em `Attachment`** | **ADAPTAR** | **MANTER** suporte a anexos vinculados à mensagem (`image`, `audio`, `document`/`file`), **ADAPTAR** ActiveStorage (S3/Azure/GCS) para armazenamento em **disco local (volume Docker)** via `FileField` do Django, com validação de tipo/tamanho e download/upload integrado à Evolution API v2. |
| **Respostas Rápidas (`CannedResponse`)** | **MANTER** | `short_code` único e `content`, com busca por `/` ou termo (`short_code` / `content`). |
| **Contatos (`Contact` + suporte a Grupos WhatsApp `@g.us`)** | **ADAPTAR** | **MANTER** cadastro, busca e edição de contatos (`name`, `phone_number`, `email` opcional, `identifier`/JID), **ADAPTAR** para suportar **grupos do WhatsApp (`@g.us`)** (identificação de grupo vs contato individual, metadata do grupo e autor/participante de cada mensagem recebida no grupo). |
| **Notas do Contato (`Note`)** | **ADAPTAR** | No Chatwoot há `Message(private=true)` (nota interna da conversa) e `Note` (nota no perfil do contato). Mantém-se `Message(private=true)` obrigatoriamente; `Note` no contato depende de confirmação do usuário (em Dúvidas). |
| **Tempo Real (`ActionCableListener` / `RoomChannel`)** | **ADAPTAR** | **MANTER** arquitetura orientada a eventos pós-commit disparando mensagens WebSocket para clientes conectados; **ADAPTAR** de ActionCable/Wisper para **Django Channels + Redis Channel Layer** com eventos explícitos de conversa, mensagem, atribuição, status e digitação/presença (se aplicável). |
| **Relatórios e Métricas (`ReportingEvent` + `V2::Reports`)** | **ADAPTAR** | **MANTER** tabela de eventos analíticos (`first_response`, `reply_time`, `conversation_resolved`) + agregações por período, por atendente e por equipe; **CORTAR** métricas de bot (`bot_resolutions`, `bot_handoffs`), labels e outros canais. |
| **Etiquetas / Labels (`Label`, `ActsAsTaggableOn`)** | **CORTAR** | Explicitamente excluído do escopo MVP ("Etiquetas/labels NÃO entraram (ficam fora)"). |
| **Help Center / Portal (`Portal`, `Category`, `Folder`, `Article`)** | **CORTAR** | Fora do escopo MVP. |
| **Campanhas (`Campaign`)** | **CORTAR** | Fora do escopo MVP. |
| **CSAT (`CsatSurveyResponse`)** | **CORTAR** | Fora do escopo MVP. |
| **Macros (`Macro`)** | **CORTAR** | Fora do escopo MVP. |
| **Automações (`AutomationRule`)** | **CORTAR** | Fora do escopo MVP. |
| **Custom Attributes (`CustomAttributeDefinition`, JSONB `custom_attributes`)** | **CORTAR** | Fora do escopo MVP (reduz complexidade de validação dinâmica e filtros avançados; campos extras de WhatsApp/grupo ficam em campos estruturados ou `metadata` interno controlado). |
| **Custom Filters (`CustomFilter`)** | **CORTAR** | Fora do escopo MVP (filtros padrão por status, atribuição e equipe atendem o MVP). |
| **Conversas Participantes e Menções (`ConversationParticipant`, `Mention`)** | **CORTAR** | Não solicitado no MVP; menções `@agente` em notas internas e notificações por email/FCM/WebPush (`NotificationSubscription`) ficam fora do MVP inicial (salvo confirmação). |
| **Working Hours / Out-of-Office / Greeting (`WorkingHour`, `MessageTemplates::HookExecutionService`)** | **CORTAR** | Não solicitado no MVP (mantido apenas em Dúvidas caso o usuário queira métricas em horário comercial ou mensagem de ausência). |
| **Auto-resolução de conversas (`ConversationsResolutionSchedulerJob`)** | **CORTAR** | Não solicitado no MVP (registrado em Dúvidas para confirmar se é desejado). |
| **Importação/Exportação em massa (`DataImport`, `ContactsExportJob`)** | **CORTAR** | Não solicitado no MVP. |

---

## 4. Mapeamento MVP (Chatwoot v4.1.0 → Django POO)

A arquitetura proposta em `/home/luan/whatsapp-inbox` segue **POO em blocos bem definidos**, separando claramente:
- **Camada de Domínio/Dados (`models.py`)**: entidades relacionais PostgreSQL e regras intrínsecas de integridade.
- **Camada de Aplicação/Serviços (`services/*.py`)**: classes de serviço sem estado acoplado ao HTTP (ex.: herdando de `BaseService` / `Command`), orquestrando transações (`transaction.atomic`), validações de negócio, gravação de eventos de relatório e disparo de notificações/tasks pós-commit (`transaction.on_commit`).
- **Camada de Transporte REST (`serializers.py`, `views.py`, `permissions.py`)**: DRF ViewSets finos que validam entrada, checam `BasePermission` e delegam para os Services.
- **Camada Assíncrona (`tasks.py`)**: workers Celery para I/O externo com a Evolution API v2, download/processamento de mídia e cálculo/persistência assíncrona se necessário.
- **Camada Tempo Real (`consumers.py`, `events.py`)**: Django Channels com `AsyncJsonWebsocketConsumer` e dispatcher tipado de eventos via Redis.

### 4.1 Estrutura proposta de Apps Django

1. **`core`**: configurações base, classe abstrata `TimeStampedModel`, exceções de domínio (`DomainError`, `PermissionDeniedError`), `BaseService`, utilitários de paginação e Storage local de mídia.
2. **`accounts`**: usuários (`User` customizado), perfis (`admin` x `agent`), autenticação, equipes/setores (`Team`, `TeamMembership`), permissões DRF.
3. **`contacts`**: contatos individuais e grupos do WhatsApp (`Contact`, `WhatsAppGroupParticipant` ou metadados de grupo).
4. **`conversations`**: caixa compartilhada (`Inbox`), conversas (`Conversation`), mensagens (`Message`), notas internas (`private=True`), anexos em disco local (`Attachment`), mensagens de atividade (`activity`), respostas rápidas (`CannedResponse`).
5. **`whatsapp`**: cliente HTTP OO para Evolution API v2 (`EvolutionClient`), ingestão e roteamento de webhooks (`WebhookDispatcher` e handlers), envio de mensagens e mídia (`WhatsAppOutboundService`) e tasks Celery (detalhamento de payloads/endpoints fica a cargo do documento `whatsapp-evolution.md`).
6. **`realtime`**: Django Channels (`InboxConsumer`), serviço de publicação (`RealtimeBroadcaster`) e contrato de eventos WebSocket.
7. **`reports`**: eventos analíticos (`ReportingEvent`) e serviços de consulta/agregação (`ReportSummaryService`, `AgentReportService`, `TeamReportService`).

### 4.2 Tabela de Mapeamento Completo por Funcionalidade do MVP

| Funcionalidade MVP | Chatwoot v4.1.0 (Modelos / Serviços / Jobs) | Equivalente Django POO (Apps, Models, Services, Tasks, Channels, Permissões) |
|---|---|---|
| **Login de atendentes & Perfis (Admin x Atendente)** | `User`, `AccountUser` (`role`: `agent`/`administrator`), `DeviseTokenAuth`, `Api::V1::Accounts::AgentsController`, `AgentBuilder`, `UserPolicy` | **App `accounts`:**<br>• Model `User(AbstractUser)` com `role` (`ADMIN`, `AGENT`), `display_name`, `is_active`, `availability`.<br>• Service `AgentManagementService` (criar/ativar/desativar atendente, redefinir senha).<br>• Permissões DRF: `IsAdminUserRole`, `IsAgentOrAdmin`. |
| **Caixa de entrada compartilhada** | `Inbox`, `InboxMember`, `ConversationFinder`, `Api::V1::Accounts::ConversationsController` | **App `conversations`:**<br>• Model `Inbox` (configuração da instância Evolution conectada) + `Conversation`.<br>• Query/Service `ConversationFilterService` (filtros por status, `mine`/`unassigned`/`assigned`/`all`, `team_id`, busca textual `icontains`/GIN).<br>• Permissão: `IsAgentOrAdmin` (+ regra de visibilidade se restrita por equipe). |
| **Atribuir conversa a atendente** | `Conversation#assignee_id`, `AssignmentHandler`, `Api::V1::Accounts::Conversations::AssignmentsController`, `ActivityMessageJob` | **App `conversations`:**<br>• Service `ConversationAssignmentService.assign_agent(conversation, assignee, actor)` — atualiza `assignee`, cria `Message(message_type=ACTIVITY)` e publica evento `conversation.assigned` / `conversation.updated` via `RealtimeBroadcaster`. |
| **Equipes / Setores** | `Team`, `TeamMember`, `TeamsController`, `TeamMembersController`, `TeamPolicy` | **App `accounts` + `conversations`:**<br>• Models `Team(name, description)` e `TeamMembership(team, user)`.<br>• Service `TeamManagementService` (CRUD equipe e gestão de membros).<br>• `Conversation.team` (`FK Team`, `null=True`) + `ConversationAssignmentService.assign_team(...)`.<br>• Permissão: leitura por `IsAgentOrAdmin`; CRUD por `IsAdminUserRole`. |
| **Status Aberta / Pendente / Resolvida** | `Conversation#status` (`open`, `pending`, `resolved`), `ConversationsController#toggle_status`, `Conversation#reopen_conversation` | **App `conversations`:**<br>• Enum `ConversationStatus` (`OPEN`, `PENDING`, `RESOLVED`) na `Conversation`.<br>• Service `ConversationStatusService.change_status(conversation, new_status, actor)` — valida transição, registra `Message(ACTIVITY)`, atualiza `resolved_at`, grava `ReportingEvent(CONVERSATION_RESOLVED)` quando vai para `RESOLVED` e emite evento WebSocket. |
| **Mensagens texto (envio/recebimento)** | `Message` (`incoming`/`outgoing`), `Messages::MessageBuilder`, `SendReplyJob`, `Base::SendOnChannelService`, `Whatsapp::SendOnWhatsappService`, `Whatsapp::IncomingMessageBaseService` | **Apps `conversations` + `whatsapp`:**<br>• Model `Message` (`conversation`, `sender_user`, `sender_contact`, `participant_jid`/`participant_name` para grupos, `direction`/`message_type`: `INCOMING`/`OUTGOING`/`ACTIVITY`, `is_private`, `status`: `PENDING`/`SENT`/`DELIVERED`/`READ`/`FAILED`, `external_id` único p/ deduplicação, `echo_id`).<br>• Service `MessageOutboundService.send(...)` cria `Message` e agenda task Celery `send_whatsapp_message_task.delay(message.id)` via `on_commit`.<br>• Service `MessageInboundService.receive(...)` processa webhook Evolution com idempotência por `external_id`. |
| **Mídia (imagem, áudio, documento)** | `Attachment` (`file_type`, `extension`), `ActiveStorage::Blob`, `UploadController`, `Messages::MessageBuilder#process_attachments` | **Apps `conversations` + `whatsapp`:**<br>• Model `Attachment` (`message`, `file_type`: `IMAGE`/`AUDIO`/`DOCUMENT`, `file = FileField(upload_to=...)`, `mime_type`, `file_name`, `file_size`).<br>• Service `LocalMediaStorageService` salvando no volume Docker (`MEDIA_ROOT`), validando MIME e tamanho.<br>• Tasks Celery: `download_inbound_media_task` (baixa mídia/base64 da Evolution e salva em disco local) e `send_whatsapp_message_task` (envia arquivo local para Evolution). |
| **Notas internas** | `Message` (`private: true`), `ActionCableListener` (filtra `contact_tokens` se `message.private?`), `Base::SendOnChannelService#invalid_message?` (bloqueia envio externo) | **App `conversations`:**<br>• `Message(is_private=True, message_type=OUTGOING, sender_user=agent)` — `MessageOutboundService` **nunca** dispara task para Evolution quando `is_private=True`; `RealtimeBroadcaster` envia apenas para os agentes autenticados no WebSocket. |
| **Respostas rápidas** | `CannedResponse` (`short_code`, `content`), `CannedResponsesController` | **App `conversations` (ou `canned_responses`):**<br>• Model `CannedResponse(short_code, content, created_by)` com índice único em `short_code` (case-insensitive).<br>• Service `CannedResponseService` + ViewSet DRF com filtro `?search=` priorizando prefixo de `short_code`. |
| **Contatos + Grupos WhatsApp** | `Contact`, `ContactInbox` (`source_id`), `ContactsController` | **App `contacts`:**<br>• Model `Contact` (`name`, `phone_number`, `whatsapp_jid` único — ex.: `55...@s.whatsapp.net` ou `1203...@g.us`, `is_group`, `avatar`, `email`, `last_activity_at`).<br>• Para grupos (`is_group=True`), `Conversation` representa o chat do grupo, enquanto cada `Message` incoming guarda os dados do remetente participante (`sender_jid` / `sender_name` ou FK para `Contact` do participante).<br>• Service `ContactResolutionService` (busca/cria contato ou grupo de forma atômica via `get_or_create` / lock). |
| **Tempo real (WebSocket)** | `RoomChannel`, `ActionCableListener`, `ActionCableBroadcastJob`, `Events::Types` | **App `realtime`:**<br>• `InboxConsumer(AsyncJsonWebsocketConsumer)` autenticado no handshake, inscrito no grupo `inbox_agents` (e opcionalmente `team_<id>` / `user_<id>`).<br>• `RealtimeBroadcaster` publica no Redis Channel Layer eventos: `conversation.created`, `conversation.updated`, `conversation.status_changed`, `conversation.assigned`, `message.created`, `message.updated`. |
| **Relatórios / Métricas** | `ReportingEvent`, `ReportingEventListener`, `Api::V2::Accounts::ReportsController`, `SummaryReportsController`, `MetricBuilder`, `AgentSummaryBuilder`, `TeamSummaryBuilder` | **App `reports`:**<br>• Model `ReportingEvent` (`event_type`: `FIRST_RESPONSE`, `REPLY_TIME`, `CONVERSATION_RESOLVED`; `duration_seconds`; `conversation`; `agent`; `team`; `started_at`; `ended_at`).<br>• Service `ReportingEventRecorder` acionado pelos serviços de mensagem e status.<br>• Services de consulta: `ReportOverviewService`, `AgentSummaryReportService`, `TeamSummaryReportService`.<br>• Permissão DRF: `IsAdminUserRole` (espelhando `ReportPolicy#view?` do Chatwoot). |

---

## 5. Detalhamento da Arquitetura POO Proposta (Django / DRF / Celery / Channels)

### 5.1 Camada de Serviços e Desacoplamento de Callbacks

No Chatwoot, grande parte das regras roda em **callbacks ActiveRecord** (`Conversation#execute_after_update_commit_callbacks`, `Message#execute_after_create_commit_callbacks`) e **event listeners** via Wisper. Em Python/Django, acoplar efeitos colaterais em `signals` (`post_save`) dificulta testes unitários e rastreabilidade.

A arquitetura recomendada substitui `ActiveRecord callbacks` + `Wisper` por **Services explícitos orientados a objetos**:
- **`BaseService` (classe abstrata):** encapsula execução transacional, logging estruturado e emissão de eventos somente após commit (`transaction.on_commit`).
- **Serviços de domínio (`ConversationStatusService`, `ConversationAssignmentService`, `MessageOutboundService`, `MessageInboundService`, `ContactResolutionService`):** são os únicos pontos de mutação de estado relevante, garantindo que toda mudança de status, atribuição ou nova mensagem:
  1. Valide invariantes de domínio (ex.: não enviar nota privada ao WhatsApp; não aceitar `external_id` duplicado);
  2. Registre mensagens de `activity` na linha do tempo;
  3. Grave `ReportingEvent` (`first_response`, `reply_time`, `conversation_resolved`);
  4. Enfileire tasks Celery (`send_whatsapp_message_task`, `download_inbound_media_task`);
  5. Publique no Django Channels via `RealtimeBroadcaster`.

### 5.2 Estratégia de Concorrência, Idempotência e Ordem

1. **Deduplicação de mensagens Evolution API (`external_id`):** índice `UNIQUE` em `Message.external_id` (quando não nulo) combinado com lock distribuído curto em Redis (`SETNX`) durante a ingestão do webhook, equivalente ao `message_under_process?` do `Whatsapp::IncomingMessageBaseService`.
2. **Prevenção de loop (`fromMe` / mensagens do sistema):** mensagens enviadas pelo painel nascem com `external_id=None` até o retorno da Evolution; quando o webhook retorna o `key.id`, a task ou o handler de webhook reconcilia pelo `external_id` sem re-enfileirar envio (equivalente ao `outgoing_message_originated_from_channel?` de `Base::SendOnChannelService`).
3. **Numeração sequencial amigável (`display_id`):** utilização de `AutoField`/sequência PostgreSQL dedicada na criação de `Conversation`, evitando triggers ocultos no banco ou mantendo geração explícita via `Sequence` do PostgreSQL.
4. **Atualizações fora de ordem no WebSocket:** seguindo o mesmo cuidado de `ActionCableBroadcastJob#prepare_broadcast_data`, o `RealtimeBroadcaster` serializa o estado atual da conversa após o commit no banco antes de emitir o payload ao Channels.

### 5.3 Estratégia de Testes (`pytest`)

Cada etapa de implementação terá suíte `pytest` (`pytest-django`, `pytest-asyncio` para consumers Channels, `celery_app` em modo eager ou mocks de cliente HTTP `EvolutionClient`):
- **Testes unitários de serviços POO:** regras de transição de status, bloqueio de envio externo para nota interna, cálculo de `first_reply` / `waiting_since` / `ReportingEvent`.
- **Testes de API DRF:** autenticação, permissões `Admin` vs `Agent` (ex.: agente não acessa `/reports/` nem CRUD de usuários/equipes), filtros de conversas e upload de mídia local.
- **Testes de tasks Celery e webhook:** idempotência por `external_id`, mensagens de grupo `@g.us`, persistência de mídia em `MEDIA_ROOT` temporário.
- **Testes de WebSocket (`Channels`):** conexão autenticada com `WebsocketCommunicator` e recebimento de eventos `message.created` / `conversation.updated` sem vazamento de dados inválidos.

---

## Dúvidas para o usuário

As seguintes informações não estão definidas nas decisões atuais do projeto ou dependem de regra de negócio específica e precisam de definição antes da implementação:

1. **Single-org vs. Multi-tenancy:** O sistema atenderá exclusivamente uma única empresa/operação (sem tabela `Account` multi-tenant) ou precisa suportar múltiplas organizações isoladas no mesmo servidor?
2. **Visibilidade de conversas para Atendentes:** Um usuário com perfil **atendente** deve enxergar **todas** as conversas da caixa compartilhada (como no Chatwoot CE padrão) ou apenas as conversas atribuídas a ele, sem atribuição e/ou da sua equipe/setor?
3. **Quantidade de caixas/instâncias Evolution:** O sistema gerenciará exatamente **uma única instância/número** WhatsApp fixa via configuração (`.env` / registro único) ou precisa permitir cadastrar múltiplas instâncias/caixas no painel admin no futuro?
4. **Atribuição automática (Round-Robin) e regras de Equipe:**
   - O sistema deve fazer auto-atribuição round-robin entre atendentes online (como `AutoAssignment::AgentAssignmentService` do Chatwoot) ou apenas atribuição manual?
   - Ao transferir uma conversa para outra equipe/setor, se o atendente atual não fizer parte dessa equipe, o `assignee` deve ser removido automaticamente (comportamento do `AssignmentHandler` do Chatwoot)?
5. **Reabertura de conversas resolvidas e auto-resolução:**
   - Quando uma conversa está com status `resolved` e chega uma nova mensagem do contato (ou enviada pelo celular), ela deve reabrir automaticamente para `open` ou iniciar uma nova conversa?
   - Deve existir encerramento automático por inatividade (`auto_resolve_duration`), ou apenas resolução manual pelos atendentes?
6. **Escopo de "Notas internas":** No Chatwoot existem dois recursos: mensagem privada dentro da conversa (`Message` com `private: true`) e notas fixas no cadastro do contato (`Note`). O MVP precisa apenas de notas internas dentro da conversa, também das notas no cadastro do contato, ou ambos?
7. **Regras de negócio para Grupos do WhatsApp (`@g.us`):**
   - Grupos devem aparecer misturados na mesma caixa de entrada compartilhada ou em uma aba/filtro separado?
   - Qualquer atendente com acesso à caixa pode responder em grupos ou há restrição?
   - Participantes de um grupo que enviam mensagens devem gerar registros separados na lista de `Contatos` ou apenas metadados de remetente na mensagem do grupo?
8. **Métricas obrigatórias dos Relatórios e Horário Comercial:**
   - Quais métricas exatas devem existir no MVP (ex.: volume de conversas, mensagens recebidas/enviadas, conversas resolvidas, tempo de primeira resposta, tempo médio de resposta, tempo médio de resolução, ranking por atendente e por equipe)?
   - O cálculo de tempos precisa considerar **horário comercial** (`WorkingHour` do Chatwoot) ou apenas tempo corrido 24/7?
   - É necessária exportação CSV nos relatórios do MVP?
9. **Matriz de permissões Admin x Atendente:** Além de gerenciar atendentes, gerenciar equipes e visualizar relatórios (restritos a Admin), quem pode:
   - Criar, editar e excluir **respostas rápidas** (`CannedResponse`)?
   - Excluir ou mesclar **contatos** (`Contact`)?
   - Reatribuir uma conversa que já está atribuída a outro atendente?
10. **Políticas de Mídia em disco local:**
    - Qual o tamanho máximo permitido por tipo de arquivo (imagem, áudio, documento) e quais extensões/MIME types devem ser bloqueados ou aceitos?
    - Há política de retenção/limpeza automática de mídias antigas no volume Docker?
11. **Autenticação e criação de usuários:**
    - Qual método de autenticação é preferido para a API/SPA (JWT com refresh token ou sessão HTTPOnly)?
    - Os atendentes serão criados diretamente pelo Admin já com senha definida (sem depender de SMTP), ou haverá envio de e-mail de convite e recuperação de senha via SMTP?
12. **Migração do Chatwoot atual:** Na futura substituição do Chatwoot, será necessário migrar histórico (contatos, conversas, mensagens, anexos, usuários, equipes e respostas rápidas) do banco atual para o novo sistema ou a operação iniciará com base zerada?
13. **Disponibilidade de atendentes e contagem de não lidas:**
    - É necessário controlar status de disponibilidade do atendente (`online`, `ocupado`, `offline`) e presença em tempo real?
    - A contagem de mensagens não lidas / "marcar como não lida" deve ser compartilhada por conversa (`agent_last_seen_at`, como no Chatwoot) ou individual por atendente?
14. **Ações complementares em mensagens:** O MVP precisa suportar resposta citada (`reply` / `in_reply_to`), exclusão de mensagem ou edição de contato diretamente pela conversa?
