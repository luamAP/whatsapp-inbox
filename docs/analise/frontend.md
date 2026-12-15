# Análise de Frontend e Tempo Real — Chatwoot v4.1.0 para o Novo App (`whatsapp-inbox`)

## 1. Visão Geral da Arquitetura Analisada (Chatwoot v4.1.0)

O frontend do dashboard do Chatwoot v4.1.0 (analisado em `referencias/chatwoot-v4.1.0/app/javascript/dashboard` e `app/javascript/v3`) é construído em **Vue 3** (`^3.5.12`), **Vite** (`^5.4.17`), **Vue Router** (`~4.4.5`), **Vuex** (`~4.1.0`), **Tailwind CSS** (`^3.4.13`) e **Axios** (`^1.8.2`), com comunicação em tempo real via **`@rails/actioncable`** (`6.1.3`).

Características estruturais relevantes identificadas no código-fonte:
- **Transição interna v3 → v4**: o projeto possui componentes legados (Options API + SCSS + mixins como `inboxMixin` e `fileUploadMixin`) coexistindo com componentes novos em `app/javascript/dashboard/components-next/` (Composition API `<script setup>` + Tailwind puro, ex.: `components-next/sidebar/Sidebar.vue`, `components-next/message/`, `components-next/Contacts/`), alternados pela feature flag `CHATWOOT_V4`.
- **Estado global fragmentado em Vuex**: `app/javascript/dashboard/store/index.js` registra **51 módulos Vuex** (muitos de recursos fora do escopo, como `captain*`, `portals`, `articles`, `categories`, `campaigns`, `csat`, `sla`, `macros`, `automations`, `labels`, `billing`, etc.).
- **Multi-tenancy acoplado às rotas e API**: quase todas as rotas começam com `/app/accounts/:accountId/...` e `ApiClient.js` injeta `/api/v1/accounts/${accountIdFromRoute}/...` lendo diretamente `window.location.pathname`.
- **Upload acoplado ao Rails ActiveStorage**: `ReplyBottomPanel.vue` e `ReplyBox.vue` usam `activestorage` (`direct_upload_url: '/rails/active_storage/direct_uploads'`) para envio direto antes de criar a mensagem.
- **Tempo real via ActionCable**: `ActionCableConnector` (`helper/actionCable.js`) herda de `BaseActionCableConnector` (`shared/helpers/BaseActionCableConnector.js`), assina `RoomChannel` (`app/channels/room_channel.rb`), envia heartbeat de presença a cada 20s e despacha ações na store conforme eventos emitidos por `ActionCableListener` (`app/listeners/action_cable_listener.rb`) via `ActionCableBroadcastJob`.

---

## 2. Análise Detalhada do Chatwoot v4.1.0: Manter, Adaptar ou Cortar

### 2.1 Rotas e Controle de Acesso

Arquivos analisados: `routes/index.js`, `routes/dashboard/dashboard.routes.js`, `routes/dashboard/conversation/conversation.routes.js`, `routes/dashboard/contacts/routes.js`, `routes/dashboard/settings/settings.routes.js`, `routes/dashboard/settings/reports/reports.routes.js`, `routes/dashboard/settings/agents/agent.routes.js`, `routes/dashboard/settings/teams/teams.routes.js`, `routes/dashboard/settings/canned/canned.routes.js`, `routes/dashboard/settings/inbox/inbox.routes.js`, `routes/dashboard/settings/account/account.routes.js`, `routes/dashboard/settings/profile/profile.routes.js`, `routes/dashboard/notifications/routes.js`, `routes/dashboard/inbox/routes.js`, `v3/views/routes.js`, `helper/routeHelpers.js`, `helper/permissionsHelper.js`, `constants/permissions.js`.

| Grupo / Rota no Chatwoot | Decisão | Justificativa e Destino no Novo App |
|---|---|---|
| `login`, `auth_reset_password` (`v3/views/routes.js`) | **ADAPTAR** | Manter tela de login de atendentes (email/senha). Cortar `auth_signup` (cadastro público), `GoogleOAuthButton` e parâmetros de SSO se não aplicáveis. |
| `home` (`dashboard`), `inbox_conversation` (`conversation.routes.js`) | **MANTER / ADAPTAR** | Rota principal da caixa de entrada compartilhada (`/conversations` e `/conversations/:conversationId`), removendo o prefixo multi-tenant `:accountId`. |
| `team_conversations`, `conversations_through_team` | **MANTER / ADAPTAR** | Filtragem da caixa de entrada por equipe/setor (`/teams/:teamId` e `/teams/:teamId/conversations/:conversationId`). |
| `conversation_mentions`, `conversation_unattended`, `conversation_participating` | **ADAPTAR** | Avaliar se entram no MVP como atalhos da sidebar (não atendidas e menções em notas internas são úteis; `participating`/watchers podem ser cortados). |
| `inbox_dashboard`, `conversation_through_inbox` | **CORTAR / SIMPLIFICAR** | Como haverá apenas **um número WhatsApp** conectado via Evolution API v2, não há necessidade de navegação por múltiplas inboxes na sidebar. |
| `label_conversations`, `conversations_through_label` | **CORTAR** | Etiquetas/labels estão explicitamente fora do escopo do MVP. |
| `folder_conversations`, `conversations_through_folders` | **CORTAR** | Pastas/visualizações customizadas (`customViews`) não fazem parte do escopo MVP. |
| `inbox_view` (`inbox/routes.js`), `notifications_index` | **ADAPTAR** | Manter central de notificações ou alertas simples (menções/atribuições) de forma enxuta; cortar complexidade da view duplicada `inbox_view` vs `dashboard`. |
| `contacts_dashboard_index`, `contacts_edit` (`contacts/routes.js`) | **MANTER / ADAPTAR** | Manter listagem, busca e detalhe/edição de contatos (`/contacts`, `/contacts/:contactId`). Cortar `segments/:segmentId` e `labels/:label`. |
| `account_overview_reports`, `conversation_reports`, `agent_reports_index/show`, `team_reports_index/show` (`reports.routes.js`) | **MANTER / ADAPTAR** | Manter relatórios de visão geral, conversas, por atendente e por equipe, protegidos por permissão de `administrator`. |
| `inbox_reports*`, `label_reports`, `sla_reports`, `csat_reports`, `bot_reports` | **CORTAR** | Fora do escopo MVP (labels, SLA, CSAT, bots e multi-inbox). |
| `agent_list` (`agent.routes.js`) | **MANTER / ADAPTAR** | CRUD de atendentes e definição de papel (`administrator` vs `agent`), restrito a `administrator`. |
| `settings_teams_list`, `settings_teams_new`, `settings_teams_edit` (`teams.routes.js`) | **MANTER / ADAPTAR** | CRUD de equipes/setores e gerenciamento de membros da equipe, restrito a `administrator`. |
| `canned_list` (`canned.routes.js`) | **MANTER** | CRUD de respostas rápidas (`short_code` + `content`), acessível a atendentes e admins conforme política do projeto. |
| `profile_settings_index` (`profile.routes.js`) | **ADAPTAR** | Perfil do atendente logado: nome, avatar, troca de senha, assinatura de mensagem, preferências de alerta sonoro e tecla de envio (`Enter` vs `Ctrl/Cmd+Enter`). |
| `general_settings_index` (`account.routes.js`) | **ADAPTAR / REDUZIR** | Se houver configurações gerais da organização (nome, auto-resolução), manter versão mínima para `administrator`; remover billing, deleção de conta e version-check do Chatwoot. |
| `settings_inbox_list`, `settings_inbox_new`, `settings_inboxes_page_channel` | **CORTAR (criação) / ADAPTAR (status)** | O app **não** cria instância nem exibe QR Code. Opcionalmente exibir apenas painel somente-leitura para admin com status da conexão Evolution API (`CONNECTION_UPDATE`). |
| `captainRoutes`, `campaignsRoutes`, `helpcenterRoutes`, `searchRoutes` (parcial), `automation`, `macros`, `labels`, `attributes`, `sla`, `integrations`, `agentBots`, `auditlogs`, `billing`, `customRoles`, `account_suspended` | **CORTAR** | Todos esses módulos estão fora do escopo MVP. (Busca global simplificada de conversas/mensagens pode ser integrada diretamente na caixa de entrada). |
| `permissionsHelper.js` / `routeHelpers.js` | **ADAPTAR** | Simplificar o modelo de permissões para dois papéis claros: `administrator` e `agent`, eliminando `custom_role` e validação de conta suspensa. |

---

### 2.2 Interface e Componentes

#### A) Layout Principal e Sidebar (`App.vue`, `Dashboard.vue`, `components-next/sidebar/Sidebar.vue`)
- **MANTER**:
  - Layout em colunas responsivas (barra lateral de navegação + lista de conversas + área de chat + painel lateral opcional do contato).
  - Indicador de desconexão de rede/WebSocket (`NetworkNotification.vue`), notificações toast/snackbar (`SnackbarContainer.vue`), alternância de layout condensado/expandido em telas menores.
  - Menu do perfil no rodapé da sidebar com status de disponibilidade (`online`, `busy`, `offline`) e logout.
- **ADAPTAR**:
  - Simplificar `Sidebar.vue` para exibir apenas: Conversas (Todas / Minhas / Não atribuídas ou por Equipe), Contatos, Relatórios (admin), Configurações (Respostas Rápidas; e para admin: Atendentes, Equipes, Status WhatsApp).
  - Remover `SidebarAccountSwitcher`, `AddAccountModal`, `AccountSelector`, `UpdateBanner`, `PaymentPendingBanner`, `PendingEmailVerificationBanner`, `UpgradePage`, `AddLabelModal`.
  - Botão de "Nova Conversa" (`ComposeConversation.vue`): adaptar para buscar/criar contato por telefone WhatsApp e iniciar conversa diretamente na instância única conectada, sem seletor de inbox nem seletor de template HSM.

#### B) Lista de Conversas (`ChatList.vue`, `ChatListHeader.vue`, `ChatTypeTabs.vue`, `ConversationBasicFilter.vue`, `ConversationCard.vue`, `MessagePreview.vue`)
- **MANTER**:
  - Abas de filtro por atribuição (`ChatTypeTabs.vue`): **Minhas** (`me`), **Não atribuídas** (`unassigned`) e **Todas** (`all`) com contadores em tempo real (`conversationStats`).
  - Filtro básico (`ConversationBasicFilter.vue`) de **Status**: `open` (aberta), `pending` (pendente), `resolved` (resolvida) e `all` (todas); e **Ordenação**: atividade mais recente/antiga, criação, tempo de espera (`waiting_since`).
  - Virtualização da lista (`vue-virtual-scroller` ou equivalente) + paginação infinita (`IntersectionObserver`) para suportar alto volume sem travar o navegador.
  - Card da conversa (`ConversationCard.vue`): avatar, nome do contato, prévia da última mensagem (`MessagePreview.vue` com ícones para imagem, áudio, documento, nota interna e atividade), timestamp relativo (`TimeAgo`), badge de não lidas, nome do atendente atribuído quando na aba "Todas", menu de contexto e seleção em massa (atribuir atendente, atribuir equipe, alterar status).
- **ADAPTAR**:
  - **Suporte a Grupos do WhatsApp**: diferenciar visualmente conversas individuais de grupos (ex.: ícone/badge de grupo no avatar/título, e na prévia da última mensagem mostrar o nome/telefone de quem enviou dentro do grupo, ex.: `João: Olá`).
  - **Remover de `ConversationBasicFilter.vue`**: status `snoozed` (adiada) e ordenação por `priority` (não estão no MVP).
  - **Remover de `ConversationCard.vue`**: `CardLabels` (etiquetas), `PriorityMark`, `SLACardLabel`, `InboxName` (só há 1 canal WhatsApp).
  - **Substituir `ConversationFilter.vue` (filtros avançados JSON-logic)** por uma barra de busca/filtro simples (busca por texto/telefone/nome + filtro por equipe/atendente/status).
- **CORTAR**:
  - `SaveCustomView.vue`, `DeleteCustomViews.vue`, `CmdBarConversationSnooze.vue`, lógica de labels e priority no menu de contexto e ações em massa.

#### C) Tela de Chat e Mensagens (`ConversationBox.vue`, `ConversationHeader.vue`, `MoreActions.vue`, `ResolveAction.vue`, `MessagesView.vue`, `MessageList.vue`, `Message.vue`, `MessageMeta.vue`, `bubbles/*`)
- **MANTER**:
  - Cabeçalho (`ConversationHeader.vue`): avatar + nome do contato/grupo, botão de abrir/fechar painel lateral de detalhes, e botão de ação de status (`ResolveAction.vue`).
  - Lista de mensagens (`MessagesView.vue` + `MessageList.vue`): scroll infinito para cima (mensagens anteriores), botão "ir para o fim / novas mensagens não lidas", divisor visual de mensagens não lidas, agrupamento visual de mensagens consecutivas do mesmo remetente no mesmo minuto, destaque de mensagem citada (`inReplyTo`) com scroll ao clicar.
  - Bolhas de mensagem (`components-next/message/Message.vue` e `bubbles/`):
    - Alinhamento: `incoming` à esquerda, `outgoing` à direita, `activity` centralizada (ex.: *"Conversa atribuída a Maria"*, *"Status alterado para Resolvida"*), `private` (Nota Interna) com estilo visual âmbar destacado.
    - Mídias do MVP: **imagem** (`Image.vue` + `GalleryView.vue` para ampliar/baixar), **áudio** (`Audio.vue` com player embutido), **documento/arquivo** (`File.vue` com nome e download).
    - Indicadores de entrega (`MessageMeta.vue`): `progress` (enviando), `sent` (1 check), `delivered` (2 checks), `read` (2 checks azuis), `failed` (erro + botão de reenvio).
    - Menu de contexto na mensagem: Copiar texto, Responder (`Reply To` / quote no WhatsApp), Salvar como resposta rápida (se aplicável), Apagar (se suportado).
- **ADAPTAR**:
  - **Status em `ResolveAction.vue`**: manter exclusivamente **Aberta** (`open`), **Pendente** (`pending`) e **Resolvida** (`resolved`). Cortar `SNOOZED` e o modal `ninja-keys` de adiamento.
  - **Exibição do remetente em grupos**: no Chatwoot (`Message.vue`), mensagens `incoming` mostram avatar e tooltip do contato da conversa. Em **grupos do WhatsApp**, múltiplas pessoas enviam mensagens `incoming` na mesma conversa: é obrigatório exibir o **nome (pushName) / número do participante remetente** acima do conteúdo da bolha e no avatar, para que o atendente saiba quem falou no grupo.
  - **Mensagens enviadas pelo próprio celular (`fromMe: true`)**: diferenciar ou sinalizar quando uma mensagem `outgoing` foi enviada pelo aparelho/WhatsApp Web fora do painel (sem `sender` atendente), alinhando-a à direita como `outgoing`.
  - **URLs de mídia locais**: as URLs de `attachments[].data_url` apontarão para os endpoints/volumes protegidos ou servidos pelo Django/Nginx, sem dependência de ActiveStorage/S3.
- **CORTAR**:
  - `DashboardAppFrame.vue` e abas de dashboard apps em `ConversationBox.vue`.
  - `SLACardLabel.vue`, `Linear`, `EmailTranscriptModal.vue`, `mute`/`unmute` em `MoreActions.vue`.
  - `ConversationLabelSuggestion.vue` (IA), `EmailBubble`, `CSATBubble`, `FormBubble`, `DyteBubble`, `InstagramStoryBubble`, `TranslationToggle.vue`.
  - Banners de janela de 24h (`replyWindowBannerMessage`, `replyWindowLink`) e `hasDuplicateInstagramInbox` em `MessagesView.vue`.

#### D) Caixa de Resposta (`ReplyBox.vue`, `ReplyTopPanel.vue`, `EditorModeToggle.vue`, `CannedResponse.vue`, `AudioRecorder.vue`, `ReplyBottomPanel.vue`)
- **MANTER**:
  - Alternância de abas no topo (`EditorModeToggle.vue`): **Responder** (envia para o WhatsApp) vs **Nota Interna** (visível apenas para a equipe, fundo âmbar `bg-n-solid-amber`, atalhos `Alt+L` e `Alt+P`).
  - Banner "Esta conversa não está atribuída a você — Atribuir a mim" ao digitar resposta pública (`showSelfAssignBanner`).
  - **Respostas rápidas com `/`** (`CannedResponse.vue` + `MentionBox.vue`): ao digitar `/` no editor, abrir popover filtrando pelo `short_code` e inserir o conteúdo substituindo variáveis suportadas (ex.: `{{contact.name}}`, `{{agent.name}}`).
  - **Responder a mensagem específica** (`ReplyToMessage.vue`): pré-visualização da mensagem citada acima do editor, vinculando `in_reply_to` ao payload enviado para a Evolution API (`quoted`).
  - **Envio de mídia**: upload via botão clipe, drag-and-drop e colar da área de transferência (`onPaste`), com `AttachmentPreview.vue` antes do envio (imagem, áudio, documento).
  - **Gravador de áudio** (`AudioRecorder.vue`): gravação no microfone com visualização de onda (`wavesurfer.js` + conversão para formato compatível com WhatsApp PTT) e pré-escuta antes de enviar.
  - **Seletor de emoji** (`EmojiInput.vue`) e assinatura automática opcional de atendente (`appendSignature`).
  - **Rascunhos por conversa e modo** (`draftMessages`): salvar rascunho separado para `Responder` e `Nota Interna` por `conversationId`.
  - Envio via `Enter` ou `Cmd/Ctrl + Enter` configurável pelo usuário.
- **ADAPTAR**:
  - **Upload de arquivos**: substituir `activestorage` e `vue-upload-component` com `direct_upload_url: '/rails/active_storage/direct_uploads'` por envio direto `multipart/form-data` para o endpoint DRF `/api/v1/conversations/:id/messages/` (ou upload prévio em `/api/v1/attachments/` caso se opte por envio desacoplado).
  - **Regra de envio de texto + múltiplos anexos**: no `ReplyBox.vue` (linhas 685-714), o Chatwoot já divide anexos em mensagens individuais para WhatsApp usando `getMultipleMessagesPayload`, colocando o texto como legenda apenas do primeiro anexo. Manter essa estratégia alinhada ao comportamento da Evolution API v2 (1 mídia por chamada `sendMedia` + legenda opcional).
  - **Simplificação do editor**: remover `WootMessageEditor` (ProseMirror rico usado para e-mail/web widget) e usar `ResizableTextArea` focado em texto simples + formatação WhatsApp (`*negrito*`, `_itálico_`, `~tachado~`, `` `código` ``) + autocomplete de `/` para respostas rápidas (e `@` para menções a atendentes em Nota Interna, se desejado).
- **CORTAR**:
  - `WhatsappTemplates/Modal.vue`, `ReplyEmailHead.vue`, `ArticleSearchPopover.vue`, `VideoCallButton.vue` (Dyte), `AIAssistanceButton.vue`, toggle de editor rico (`showEditorToggle`), `can_reply` bloqueando resposta após 24h.

#### E) Painel Lateral da Conversa (`ConversationSidebar.vue`, `ContactPanel.vue`, `ConversationAction.vue`, `ContactInfo.vue`, `ContactConversations.vue`)
- **MANTER**:
  - Bloco de informações do contato (`ContactInfo.vue`): avatar, nome, telefone/JID WhatsApp, e-mail (se preenchido), link para perfil completo do contato e edição rápida.
  - Bloco de ações da conversa (`ConversationAction.vue`):
    - **Atribuir atendente** (`MultiselectDropdown` com busca + botão "Atribuir a mim").
    - **Atribuir equipe/setor** (`MultiselectDropdown` com opção "Nenhuma" + lista de equipes).
  - Histórico de conversas anteriores do contato (`ContactConversations.vue`).
- **ADAPTAR**:
  - Em **conversas de grupo**, adaptar `ContactInfo.vue` / `ConversationSidebar.vue` para exibir os metadados do grupo (nome do grupo, JID `@g.us`, lista de participantes e administradores retornados pelo backend/Evolution).
  - Remover `Draggable` de reordenação persistida em `ui_settings` se quisermos layout fixo e mais previsível no MVP.
- **CORTAR**:
  - `ConversationLabels` (`LabelBox.vue`), prioridade (`assignedPriority`), `ConversationParticipant` (watchers), `CustomAttributes`, `MacrosList`, `ShopifyOrdersList`, `CopilotContainer`, `SocialIcons`, `ContactMergeModal` (avaliar se precisa ou corta no MVP — ver seção de Dúvidas).

#### F) Contatos (`ContactsIndex.vue`, `ContactManageView.vue`)
- **MANTER**:
  - Listagem paginada com busca por nome/telefone/email (debounce 300ms) e ordenação.
  - Criação/edição/exclusão de contato e bloqueio se aplicável.
  - Tela de detalhes do contato com histórico de conversas (`ContactHistory`) e notas sobre o contato (`ContactNotes`), se desejado no MVP.
- **CORTAR**:
  - Segmentos salvos (`customViews`), filtros por etiquetas (`labels`), atributos customizados dinâmicos (`ContactCustomAttributes`), exportação/importação CSV complexa (a confirmar se precisa no MVP).

#### G) Relatórios e Métricas (`LiveReports.vue`, `reports/Index.vue`, `AgentReportsIndex.vue`, `TeamReportsIndex.vue`)
- **MANTER**:
  - **Visão Geral (Live/Tempo Real)**: total de conversas abertas, não atribuídas, pendentes, e tabela ao vivo por atendente e por equipe.
  - **Relatório de Conversas por Período**: filtro de datas + agrupamento (dia/semana/mês), cards de resumo (`conversations_count`, `incoming_messages_count`, `outgoing_messages_count`, `avg_first_response_time`, `avg_resolution_time`, `resolutions_count`) e gráficos (`chart.js` / `vue-chartjs`).
  - **Relatórios por Atendente e por Equipe**: métricas agregadas por agente e por setor, com exportação CSV opcional.
- **CORTAR**:
  - `InboxReports*`, `LabelReports`, `CsatResponses`, `BotReports`, `SLAReports`, filtro `businessHours` (se horário comercial não estiver no escopo MVP — registrar dúvida).

#### H) Configurações e Admin (`settings/agents/`, `settings/teams/`, `settings/canned/`, `settings/profile/`, `settings/account/`)
- **MANTER**:
  - **Atendentes** (admin): listar, criar/convidar ou cadastrar com senha, editar papel (`administrator` / `agent`), remover/desativar.
  - **Equipes/Setores** (admin): listar, criar, editar nome/descrição e vincular/desvincular atendentes membros.
  - **Respostas Rápidas** (admin e atendente): listar, buscar, ordenar por `short_code`, criar, editar e excluir.
  - **Perfil do Usuário**: editar nome/display_name, avatar, senha, assinatura de mensagem, preferências de som de notificação e atalho de envio (`Enter` vs `Ctrl+Enter`).
- **ADAPTAR**:
  - No Chatwoot, criação de agente dispara convite por e-mail (`confirmed: false`). No MVP sem SMTP obrigatório, o admin pode cadastrar o atendente definindo senha inicial ou status ativo diretamente (registrar dúvida).
- **CORTAR**:
  - `labels`, `attributes`, `automation`, `auditlogs`, `billing`, `integrations`, `macros`, `sla`, `agentBots`, `customRoles`, criação de `inboxes`.

---

### 2.3 Tempo Real (ActionCable → Django Channels)

Arquivos analisados: `app/javascript/dashboard/helper/actionCable.js`, `app/javascript/shared/helpers/BaseActionCableConnector.js`, `app/javascript/dashboard/helper/ReconnectService.js`, `app/javascript/dashboard/helper/AudioAlerts/DashboardAudioNotificationHelper.js`, `app/listeners/action_cable_listener.rb`, `app/channels/room_channel.rb`, `app/jobs/action_cable_broadcast_job.rb`, `lib/events/types.rb`, `app/presenters/conversations/event_data_presenter.rb`, `app/models/message.rb`.

#### Como o Chatwoot opera o tempo real hoje
1. **Conexão única por sessão**: ao inicializar a conta em `App.vue`, `vueActionCable.init(store, pubsubToken)` cria uma conexão WebSocket em `/cable` assinando `RoomChannel` com `{ pubsub_token, account_id, user_id }`.
2. **Streams no servidor (`room_channel.rb`)**:
   - Stream privado do usuário: `stream_from pubsub_token` (recebe mensagens, conversas, notificações, digitação e presença).
   - Stream global da conta: `stream_from "account_#{account_id}"` (recebe eventos de contatos `contact.*`).
3. **Presença (Heartbeat)**: o cliente chama `subscription.perform('update_presence')` a cada `20.000 ms` (`PRESENCE_INTERVAL`). O servidor atualiza `OnlineStatusTracker` (Redis) e retorna `presence.update` com mapa de usuários/contatos online.
4. **Broadcast consistente (`ActionCableBroadcastJob`)**: para eventos mutáveis de conversa (`conversation.read`, `conversation.updated`, `team.changed`, `assignee.changed`, `conversation.status_changed`), o job busca o estado mais recente no banco antes de enviar, evitando que mensagens fora de ordem sobrescrevam a UI. Além disso, `mutations` em `conversations/index.js` checa `if (conversation.updated_at < selectedConversation.updated_at) return;` para descartar eventos atrasados.
5. **Reconciliação na reconexão (`ReconnectService.js`)**:
   - Ao detectar queda (`disconnected`), registra `disconnectTime` e o `lastMessageId` da conversa ativa.
   - Ao reconectar (`WEBSOCKET_RECONNECT`), se ficou offline >= 3h (`10800s`), recarrega a página; caso contrário, busca conversas modificadas (`updatedWithin = elapsed + 15s`) e sincroniza mensagens faltantes (`after: lastMessageId`).
6. **Alertas sonoros e Favicon (`DashboardAudioNotificationHelper.js`)**:
   - Ao receber `message.created`, verifica se é `INCOMING`, não enviada pelo próprio usuário, não pertence a conversa `pending`, e se a janela está oculta (ou configurado para sempre tocar); então toca o som e exibe badge no favicon.

#### Decisão para cada evento do Chatwoot no Novo App

| Evento Chatwoot (`Events::Types` / `actionCable.js`) | Decisão | Uso no Novo App (Django Channels) |
|---|---|---|
| `message.created` | **MANTER** | Adiciona nova mensagem (incoming, outgoing da UI, outgoing do celular `fromMe`, nota interna ou atividade), reconcilia `echo_id` de mensagens otimistas (`pending`), atualiza `last_activity_at`, `unread_count` e dispara alerta sonoro. |
| `message.updated` | **MANTER** | Atualiza status de entrega WhatsApp (`sent` → `delivered` → `read` → `failed`) vindo do webhook `MESSAGES_UPDATE` da Evolution API, ou edição/exclusão de mensagem. |
| `conversation.created` | **MANTER** | Insere nova conversa na lista e atualiza contadores das abas (`Minhas`, `Não atribuídas`, `Todas`). |
| `conversation.updated` | **MANTER** | Atualiza metadados da conversa (inclusive equipe, contato, `unread_count`), respeitando proteção de `updated_at` contra eventos fora de ordem. |
| `conversation.status_changed` | **MANTER** | Atualiza status (`open` / `pending` / `resolved`), move conversa entre filtros ativos e atualiza contadores. |
| `conversation.read` | **MANTER** | Zera/atualiza `unread_count` e `agent_last_seen_at` quando outro atendente (ou outra aba do mesmo atendente) lê a conversa. |
| `assignee.changed` | **MANTER** | Atualiza `assignee` da conversa e recalcula contadores das abas (`Minhas` vs `Não atribuídas`). |
| `team.changed` | **ADAPTAR (ativar)** | Emitido no backend do Chatwoot (`action_cable_listener.rb`), mas sem handler dedicado no `actionCable.js` (dependia de `conversation.updated`). No novo app, tratar explicitamente ou consolidar payload atualizado na conversa. |
| `conversation.typing_on` / `conversation.typing_off` | **MANTER / ADAPTAR** | Manter para indicar outro atendente digitando na mesma conversa (com timeout de 30s) e **adaptar** para também refletir presença de digitação/gravação recebida do contato via webhook da Evolution (`PRESENCE_UPDATE` / `composing` / `recording`), se desejado. |
| `presence.update` | **MANTER / ADAPTAR** | Manter heartbeat de presença dos atendentes online (`online` / `busy` / `offline`). Remover `contacts` de `presence.update` (WhatsApp não usa presença contínua de WebWidget, a menos que se integre `PRESENCE_UPDATE` pontual). |
| `contact.created` / `contact.updated` / `contact.deleted` | **MANTER** | Mantém o cache de contatos sincronizado nas telas de chat e de contatos. |
| `notification.created` / `notification.updated` / `notification.deleted` | **ADAPTAR** | Manter de forma enxuta para notificações de atribuição e menção em notas internas. |
| `conversation.mentioned` | **ADAPTAR** | Só manter se houver `@menção` de atendentes nas Notas Internas. |
| `whatsapp.connection_update` *(Novo)* | **ADICIONAR** | Novo evento específico para Evolution API (`open`, `close`, `connecting`), exibindo banner discreto se a instância WhatsApp desconectar. |
| `account.cache_invalidated`, `user:logout`, `page:reload`, `first.reply.created`, `contact.merged` | **CORTAR / SIMPLIFICAR** | Substituir `account.cache_invalidated` por eventos diretos de atualização de `teams` / `canned_responses` ou revalidação simples; `user:logout` pode ser substituído por fechamento WebSocket com código `4001` (token expirado/revogado). |

---

## 3. Arquitetura Proposta para o Novo Frontend (`whatsapp-inbox`)

### 3.1 Stack Técnica
- **Framework**: Vue 3 (`<script setup>`, Composition API)
- **Bundler**: Vite
- **Gerenciamento de Estado**: Pinia (substituindo o Vuex legado de 51 módulos)
- **Roteamento**: Vue Router 4 (com guards baseados em JWT/sessão e papel `administrator` | `agent`)
- **Estilização**: Tailwind CSS (design tokens limpos para modo claro/escuro, sem SCSS legado do Chatwoot v3)
- **Ícones e Utilitários**: `lucide-vue-next` (ou `@iconify/vue`), `axios`, `date-fns`, `chart.js` + `vue-chartjs`, `wavesurfer.js` (gravação/reprodução de áudio), `@tanstack/vue-virtual` ou `vue-virtual-scroller`.

### 3.2 Estrutura de Diretórios Proposta

```text
frontend/
├── index.html
├── package.json
├── vite.config.js
├── tailwind.config.js
└── src/
    ├── main.js
    ├── App.vue
    ├── config/
    │   └── env.js                      # URLs base API REST e WebSocket via import.meta.env
    ├── router/
    │   ├── index.js                    # Instância Vue Router + navigation guards (auth/role)
    │   └── routes.js                   # Definição declarativa de rotas e meta.roles
    ├── services/                       # Camada POO de comunicação HTTP e WebSocket
    │   ├── http/
    │   │   ├── ApiClient.js            # Classe base POO (Axios, interceptors JWT/refresh, erros)
    │   │   ├── AuthService.js          # Login, logout, refresh, perfil (/me)
    │   │   ├── ConversationService.js  # CRUD/listagem, filtros, status, atribuição, leitura, typing
    │   │   ├── MessageService.js       # Histórico paginado, envio texto/nota/mídia FormData, retry
    │   │   ├── ContactService.js       # Contatos, busca, conversas do contato, participantes de grupo
    │   │   ├── TeamService.js          # Equipes/setores e membros
    │   │   ├── AgentService.js         # Gestão de usuários atendentes/admins
    │   │   ├── CannedResponseService.js# Respostas rápidas (/)
    │   │   ├── ReportService.js        # Live stats, métricas de período, agente/equipe, CSV
    │   │   └── WhatsAppStatusService.js# Status somente-leitura da instância Evolution API
    │   ├── realtime/
    │   │   ├── WebSocketClient.js      # Classe POO cliente Django Channels (reconexão, heartbeat, dispatch)
    │   │   ├── ReconnectSyncService.js # Classe POO de reconciliação pós-reconexão (gap sync)
    │   │   └── EventBus.js             # Emitter tipado local (scroll para mensagem, alertas UI)
    │   └── media/
    │       ├── AudioRecorderService.js # Classe POO encapsulando MediaRecorder/WaveSurfer
    │       └── AudioAlertService.js    # Classe POO para alertas sonoros e badge no favicon
    ├── stores/                         # Pinia Stores
    │   ├── auth.store.js               # Usuário logado, tokens, role, disponibilidade, preferências UI
    │   ├── conversations.store.js      # Lista, conversa ativa, mensagens, paginação, envio otimista
    │   ├── conversationStats.store.js  # Contadores (minhas, não atribuídas, todas)
    │   ├── contacts.store.js           # Cache normalizado de contatos e grupos
    │   ├── agents.store.js             # Lista e presença online dos atendentes
    │   ├── teams.store.js              # Equipes/setores
    │   ├── cannedResponses.store.js    # Cache/busca de respostas rápidas
    │   ├── typing.store.js             # Status de digitação por conversationId
    │   ├── reports.store.js            # Estado dos relatórios e live stats
    │   └── ui.store.js                 # Sidebar, painel lateral, tema dark/light, toasts, status WS/WhatsApp
    ├── composables/
    │   ├── usePermissions.js           # Helpers isAdmin, canAccessRoute
    │   ├── useMessageFormatting.js     # Formatação segura WhatsApp (*bold*, _italic_, links) + DOMPurify
    │   ├── useKeyboardShortcuts.js     # Atalhos (Enter/Ctrl+Enter, Alt+L, Alt+P, Esc)
    │   └── useDrafts.js                # Persistência de rascunhos em localStorage por conversa/modo
    ├── layouts/
    │   ├── AuthLayout.vue
    │   └── DashboardLayout.vue         # Sidebar + RouterView + NotificationToast + ConnectionBanner
    ├── components/
    │   ├── common/                     # Button, Modal, Dropdown, Avatar, Badge, Spinner, Toast
    │   ├── sidebar/
    │   │   ├── AppSidebar.vue
    │   │   ├── UserProfileMenu.vue
    │   │   └── NewConversationModal.vue
    │   ├── chatlist/
    │   │   ├── ChatListPanel.vue
    │   │   ├── ChatListHeader.vue      # Busca + filtro status/ordenação + filtro equipe
    │   │   ├── AssigneeTabs.vue        # Minhas | Não atribuídas | Todas (com contadores)
    │   │   └── ConversationCard.vue    # Suporte visual a grupo (@g.us) vs contato individual
    │   ├── conversation/
    │   │   ├── ConversationPanel.vue
    │   │   ├── ConversationHeader.vue  # Status (Aberta/Pendente/Resolvida) + toggle painel lateral
    │   │   ├── MessageList.vue         # Virtual/scroll infinito + divisor não lidas
    │   │   ├── MessageBubble.vue       # Texto, imagem, áudio, documento, nota interna, atividade, grupo
    │   │   ├── MessageQuotePreview.vue # Exibição da mensagem citada (reply_to)
    │   │   ├── MediaGalleryModal.vue   # Lightbox para imagens
    │   │   ├── ReplyBox.vue            # Abas Responder | Nota Interna + /respostas rápidas + anexos + áudio
    │   │   ├── CannedResponseMenu.vue  # Autocomplete disparado por '/'
    │   │   └── ContactSidebar.vue      # Dados do contato/grupo + atribuição Atendente/Equipe + histórico
    │   ├── contacts/
    │   │   ├── ContactsTable.vue
    │   │   └── ContactFormModal.vue
    │   ├── reports/
    │   │   ├── LiveOverviewCards.vue
    │   │   ├── MetricsChart.vue
    │   │   └── SummaryTable.vue
    │   └── settings/
    │       ├── AgentFormModal.vue
    │       ├── TeamFormModal.vue
    │       └── CannedResponseModal.vue
    └── views/
        ├── LoginView.vue
        ├── InboxView.vue               # Caixa de entrada (ChatListPanel + ConversationPanel)
        ├── ContactsView.vue
        ├── ContactDetailView.vue
        ├── ReportsView.vue
        ├── ProfileView.vue
        └── settings/
            ├── AgentsSettingsView.vue
            ├── TeamsSettingsView.vue
            ├── CannedResponsesView.vue
            └── WhatsAppStatusView.vue
```

---

### 3.3 Organização Modular / POO dos Serviços

Em vez de objetos literais com chamadas `axios` soltas (como `auth.js` e `ApiClient.js` misturados no Chatwoot), recomenda-se uma hierarquia orientada a objetos limpa:

1. **`ApiClient` (classe base)**:
   - Encapsula uma instância dedicada do `axios` configurada com `baseURL` (`import.meta.env.VITE_API_BASE_URL`).
   - Configura **interceptors**:
     - Request: injeta `Authorization: Bearer <access_token>` (se JWT) ou CSRF (se cookie de sessão).
     - Response: trata `401` (refresh automático de token com fila de requisições pendentes ou redirecionamento para `/login`) e padroniza exceções (`ApiError` com `status`, `code`, `message`, `details`).
   - Fornece métodos genéricos `get(path, params)`, `post(path, data, config)`, `patch(path, data)`, `delete(path)` e `postMultipart(path, formData, onUploadProgress)`.

2. **Serviços de Domínio (herdam de `ApiClient`)**:
   - `ConversationService`: `list(filters)`, `get(id)`, `create(payload)`, `changeStatus(id, status)`, `assignAgent(id, agentId)`, `assignTeam(id, teamId)`, `markAsRead(id)`, `toggleTyping(id, isTyping, isPrivate)`, `getStats(filters)`.
   - `MessageService`: `list(conversationId, { before, after, limit })`, `sendText(conversationId, payload)`, `sendMedia(conversationId, formData, onProgress)`, `retry(conversationId, messageId)`.
   - `ContactService`, `TeamService`, `AgentService`, `CannedResponseService`, `ReportService`, `AuthService`, `WhatsAppStatusService`.

3. **`WebSocketClient` (classe POO para Django Channels)**:
   - Substitui `BaseActionCableConnector` + `ActionCableConnector`.
   - Responsabilidades:
     - Gerencia conexão nativa `WebSocket` em `wss://<host>/ws/inbox/` (autenticada via token JWT na query string/subprotocolo ou cookie de sessão, conforme definição do backend).
     - **Registro de handlers**: `on(eventType, handler)` / `registerHandlers(map)` desacoplando a classe de transporte das Pinia stores.
     - **Reconexão exponencial com jitter**: ao desconectar (`onclose`), agenda reconexão (`1s`, `2s`, `4s`, ..., máximo `30s`), atualiza `uiStore.wsStatus` (`connecting` | `connected` | `disconnected`), e evita reconectar em códigos terminais de autenticação (`4001` / `4003`).
     - **Heartbeat / Presença**: envia `{ action: 'ping' }` / `{ action: 'presence.heartbeat', status }` a cada 20–30s e detecta conexões zumbis se não houver resposta.
     - **Envio de eventos cliente → servidor** (opcional se não via REST): ex. `typing.start` / `typing.stop`.

4. **`ReconnectSyncService` (classe POO)**:
   - Inspirada no `ReconnectService.js` do Chatwoot, observa transições `disconnected → connected` do `WebSocketClient` e evento `window.online`.
   - Armazena `disconnectedAt` e o último `messageId` (ou `timestamp`) da conversa ativa.
   - Ao reconectar, chama `conversationsStore.syncSince(disconnectedAt)` e `conversationsStore.syncActiveMessages(lastMessageId)` para garantir que nenhuma mensagem recebida durante a queda seja perdida.

---

### 3.4 Mapeamento de Rotas (Vue Router)

Sem `:accountId` na URL (organização única) e com controle de acesso via `meta.roles`:

| Caminho (`path`) | Nome da Rota | View | Permissões (`meta.roles`) |
|---|---|---|---|
| `/login` | `login` | `LoginView` | Público (`guestOnly: true`) |
| `/` | `root` | Redirect → `/conversations` | Autenticado |
| `/conversations` | `conversations` | `InboxView` | `['administrator', 'agent']` |
| `/conversations/:conversationId` | `conversation_detail` | `InboxView` | `['administrator', 'agent']` |
| `/teams/:teamId/conversations` | `team_conversations` | `InboxView` | `['administrator', 'agent']` |
| `/teams/:teamId/conversations/:conversationId` | `team_conversation_detail` | `InboxView` | `['administrator', 'agent']` |
| `/contacts` | `contacts` | `ContactsView` | `['administrator', 'agent']` |
| `/contacts/:contactId` | `contact_detail` | `ContactDetailView` | `['administrator', 'agent']` |
| `/reports` | `reports` | `ReportsView` | `['administrator']` *(a confirmar se atendente vê)* |
| `/settings/canned-responses` | `settings_canned_responses` | `CannedResponsesView` | `['administrator', 'agent']` |
| `/settings/agents` | `settings_agents` | `AgentsSettingsView` | `['administrator']` |
| `/settings/teams` | `settings_teams` | `TeamsSettingsView` | `['administrator']` |
| `/settings/whatsapp` | `settings_whatsapp` | `WhatsAppStatusView` | `['administrator']` |
| `/profile` | `profile` | `ProfileView` | `['administrator', 'agent']` |

---

### 3.5 Stores Pinia Propostas

| Store | Estado Principal | Ações / Responsabilidades |
|---|---|---|
| `auth.store` | `user`, `accessToken`, `availability`, `uiSettings` (tema, tecla de envio, alertas sonoros) | `login()`, `logout()`, `fetchMe()`, `updateProfile()`, `updateAvailability()`, `isAdmin` getter. |
| `conversations.store` | `byId` (Map/objeto normalizado), `orderedIds`, `activeConversationId`, `messagesByConvId`, `filters` (`assigneeTab`, `status`, `teamId`, `search`, `sortBy`), `pagination`, `loading` | `fetchConversations()`, `selectConversation(id)`, `fetchOlderMessages(id)`, `sendMessageOptimistic()`, `retryMessage()`, `changeStatus()`, `assignAgent()`, `assignTeam()`, `markAsRead()`, handlers WS (`applyIncomingMessage`, `applyMessageUpdate`, `applyConversationUpsert`) com checagem de `updated_at` e deduplicação por `echo_id` / `id`. |
| `conversationStats.store` | `mineCount`, `unassignedCount`, `allCount` | `fetchStats()`, atualização incremental ou re-fetch com debounce ao receber eventos WS. |
| `contacts.store` | `byId`, `listIds`, `meta`, `activeContact` | `fetchContacts()`, `searchContacts()`, `fetchContactDetail()`, `createOrUpdateContact()`, `applyContactEvent()`. |
| `agents.store` | `agents`, `presenceMap` (`online`/`busy`/`offline`) | `fetchAgents()`, `createAgent()`, `updateAgent()`, `deleteAgent()`, `applyPresenceUpdate()`. |
| `teams.store` | `teams`, `membersByTeamId` | `fetchTeams()`, `saveTeam()`, `deleteTeam()`, `updateMembers()`. |
| `cannedResponses.store` | `items` | `fetchAll()`, `searchLocalOrRemote(query)` para o `/` na caixa de resposta, CRUD na tela de configurações. |
| `typing.store` | `typingByConversationId` | `setTyping(convId, actor, isTyping)` com timer automático de expiração (30s para atendentes; ~10s para contato WhatsApp). |
| `reports.store` | `liveStats`, `agentLiveStats`, `teamLiveStats`, `summary`, `series`, `filters` | `fetchLiveStats()`, `fetchPeriodReport()`, `exportCsv()`. |
| `ui.store` | `wsStatus`, `whatsappConnectionState`, `isContactSidebarOpen`, `toasts`, `darkMode` | Controle de banners de conexão, notificações visuais e layout responsivo. |

---

### 3.6 Contrato de Eventos WebSocket (Django Channels ↔ Frontend)

Diferente do protocolo interno do `@rails/actioncable` (`subscribe`, `identifier`, `message`), o Django Channels utilizará JSON direto sobre WebSocket com envelope padronizado:

#### Envelope Padrão Servidor → Cliente
```json
{
  "event": "message.created",
  "timestamp": "2026-01-01T12:00:00Z",
  "data": { ... }
}
```

#### Eventos Servidor → Cliente

| Evento (`event`) | Payload (`data`) esperado pelo Frontend | Ação na UI / Pinia Store |
|---|---|---|
| `connection.ready` | `{ user_id, whatsapp_state }` | Confirma autenticação WS e atualiza estado inicial da conexão WhatsApp. |
| `message.created` | `{ id, echo_id, conversation_id, message_type, content, private, status, created_at, sender, sender_participant, attachments, reply_to, conversation: { unread_count, last_activity_at, status } }` | Reconcilia mensagem otimista via `echo_id` ou insere no chat; mostra `sender_participant` se for grupo; atualiza prévia e `unread_count` no card; dispara som se `incoming` e não lida. |
| `message.updated` | `{ id, conversation_id, status, external_error, content, deleted, updated_at }` | Atualiza ticks (`sent`, `delivered`, `read`, `failed`) ou erro de entrega na bolha. |
| `conversation.created` | Objeto completo da conversa (`id`, `status`, `is_group`, `group_metadata`, `contact`, `assignee`, `team`, `last_message`, `unread_count`, `last_activity_at`, `updated_at`) | Insere conversa se compatível com os filtros atuais e atualiza contadores. |
| `conversation.updated` | Objeto atualizado da conversa + `updated_at` | Atualiza conversa na store apenas se `data.updated_at >= current.updated_at`. |
| `conversation.status_changed` | `{ id, status, updated_at, performer }` | Atualiza status (`open`/`pending`/`resolved`), remove/mantém da lista filtrada e atualiza contadores. |
| `conversation.read` | `{ id, unread_count, agent_last_seen_at, updated_at }` | Zera badge de não lidas em todas as abas abertas do usuário/equipe. |
| `assignee.changed` | `{ id, assignee, updated_at, performer }` | Atualiza atendente no card e painel lateral; atualiza contadores `Minhas` / `Não atribuídas`. |
| `team.changed` | `{ id, team, updated_at, performer }` | Atualiza equipe/setor da conversa no painel lateral e nas rotas `/teams/:teamId`. |
| `conversation.typing` | `{ conversation_id, actor: { type, id, name }, is_typing, is_private }` | Exibe indicador `"<nome> está digitando..."` (para atendente ou participante WhatsApp). |
| `presence.update` | `{ agents: { "<user_id>": "online" \| "busy" \| "offline" } }` | Atualiza bolinha de status online dos atendentes. |
| `contact.updated` / `contact.created` | Objeto completo do contato (`id`, `name`, `phone`, `jid`, `is_group`, `avatar_url`, ...) | Atualiza dados do contato na lista e nos cards de conversa vinculados. |
| `whatsapp.connection_update` | `{ state: "open" \| "close" \| "connecting", reason }` | Exibe/oculta banner de alerta caso o WhatsApp na Evolution API caia. |
| `notification.created` | `{ id, type, conversation_id, message, read_at, created_at }` | Incrementa sino de notificações (atribuição/menção). |

#### Mensagens Cliente → Servidor (via WebSocket)
- `{ "action": "presence.heartbeat", "status": "online" }` (enviado a cada 20–30s).
- `{ "action": "typing.update", "conversation_id": 123, "is_typing": true, "is_private": false }` (opcional via WS ou mantido via endpoint REST com debounce, como no Chatwoot).

---

## 4. Adaptações Críticas para WhatsApp + Evolution API v2 no Frontend

1. **Conversas de Grupo (`@g.us`)**:
   - No Chatwoot v4.1.0, `ConversationCard.vue` e `Message.vue` assumem que `conversation.meta.sender` é o único remetente `incoming`.
   - No novo frontend, uma conversa com `is_group: true` representa um **grupo**, enquanto cada mensagem `incoming` traz `sender_participant` (nome `pushName` + número do participante que enviou a mensagem). A bolha `MessageBubble.vue` e a prévia `ConversationCard.vue` devem exibir esse participante.
   - No `ContactSidebar.vue`, para grupos, exibir lista de participantes e assunto/descrição do grupo em vez de campos individuais como "empresa/email".
2. **Mensagens `fromMe: true` enviadas pelo celular**:
   - Quando alguém responde diretamente no aparelho conectado ou WhatsApp Web, a mensagem chega via webhook com `fromMe: true` (sem `sender` usuário do sistema). O frontend deve renderizá-la à direita como `outgoing` (podendo exibir um rótulo discreto `"Enviada pelo WhatsApp"` no rodapé da bolha).
3. **Mídia e Áudio (sem ActiveStorage)**:
   - Envio via `FormData` direto para a API Django (imagem, áudio, documento).
   - No recebimento, o frontend consome URLs servidas pelo backend (disco local/Nginx). É importante ter fallback visual quando uma mídia ainda estiver sendo baixada/processada em background pelo Celery ou se falhar.
   - Para áudio gravado no navegador (`AudioRecorderService`), validar se o formato gerado (`audio/ogg;codecs=opus`, `audio/webm` ou `audio/mp3`) é aceito diretamente pelo endpoint de áudio PTT da Evolution API v2 ou convertido no backend (ver Dúvidas).
4. **Remoção de restrições de 24h e HSM**:
   - Não bloquear o campo de resposta nem exibir banner de "janela de 24 horas" ou modal de Templates WhatsApp Cloud API.

---

## 5. Dúvidas para o usuário

Como não devemos preencher lacunas com suposições, seguem as dúvidas que impactam diretamente decisões de UI/UX e contratos do frontend:

1. **Autenticação e Sessão**:
   - O login de atendentes usará JWT (`access` + `refresh` em memória/storage) ou cookies de sessão HttpOnly do Django (inclusive para autenticar o handshake WebSocket do Django Channels)?
   - Haverá fluxo de "Esqueci minha senha" com envio de e-mail (SMTP configurado) no MVP, ou apenas alteração de senha pelo próprio usuário logado / reset pelo administrador?
   - Ao cadastrar um novo atendente, o admin define uma senha inicial diretamente na tela ou será enviado e-mail de convite?

2. **Escopo de Permissões (Admin vs Atendente)**:
   - Atendentes comuns podem visualizar a aba **Todas** as conversas (como no Chatwoot padrão) ou apenas **Minhas** e **Não atribuídas**?
   - Atendentes podem **reatribuir** conversas de outros atendentes/equipes, ou apenas assumir conversas não atribuídas e transferir as próprias?
   - Atendentes têm permissão para editar/excluir **Contatos** e **Respostas Rápidas** de toda a organização, ou apenas administradores podem gerenciar Respostas Rápidas?
   - Relatórios/métricas são exclusivos de `administrator` ou atendentes também visualizam algum resumo próprio?

3. **Conversas, Grupos e Mídia**:
   - Além de **imagem, áudio e documento**, **vídeos** e **figurinhas (stickers)** / **localização** / **vCard** recebidos do WhatsApp precisam ser renderizados na tela (ou basta fallback visual/download)?
   - Haverá suporte a **responder citando mensagem específica (`reply_to` / quote)** no MVP, tanto na leitura quanto no envio?
   - Haverá ação de **apagar mensagem** enviada (para todos no WhatsApp ou apenas local) e **reagir com emoji**?
   - O atendente poderá **iniciar uma nova conversa** ativa digitando um número WhatsApp (botão "Nova Conversa"), ou o MVP atende apenas conversas iniciadas por mensagens recebidas?
   - Em **grupos do WhatsApp**, o envio de áudio/mídia/texto funciona de forma idêntica às conversas individuais? Haverá `@menção` de participantes do grupo?
   - Há limite de tamanho (MB) e extensões permitidas para upload de imagem/áudio/documento na interface?

4. **Notas Internas, Assinatura e Notificações**:
   - Em **Notas Internas**, será necessário mencionar outros atendentes com `@` (e gerar notificações de menção)?
   - Deve existir opção no perfil do atendente para **assinatura automática** nas mensagens enviadas ao cliente (ex.: `*Maria:* Olá...`)?
   - Os alertas sonoros e notificações visuais no navegador (Web Notifications / badge no favicon) fazem parte do MVP?

5. **Contatos e Relatórios**:
   - Na tela de **Contatos**, quais campos são obrigatórios/exibidos além de nome e telefone (ex.: e-mail, observações/notas do contato, avatar)? Há necessidade de mesclagem de contatos ou importação/exportação CSV no MVP?
   - Quais métricas exatas e filtros devem aparecer na tela de **Relatórios** (ex.: conversas abertas/resolvidas, tempo médio de 1ª resposta, tempo médio de resolução, volume por atendente e por equipe, filtro de horário comercial, exportação CSV)?

6. **Idioma e Aparência**:
   - O novo frontend será exclusivamente em **Português (pt-BR)** (sem necessidade de `vue-i18n` multi-idioma no MVP) e terá **modo escuro (dark mode)** já no MVP?
