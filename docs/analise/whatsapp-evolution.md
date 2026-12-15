# Análise de Integração WhatsApp e Evolution API v2

Este documento analisa como o **Chatwoot v4.1.0** trata os canais WhatsApp e API, detalha o funcionamento real da **Evolution API v2** (referência clonada na versão `2.3.8`, com `baileys` `7.0.0-rc.9`) e propõe a arquitetura orientada a objetos (POO) em Python/Django para substituir o Chatwoot na integração com uma instância Evolution v2 já existente e conectada.

---

## 1. Como o Chatwoot v4.1.0 trata WhatsApp e Canal API

### 1.1 Canal nativo `Channel::Whatsapp` (Cloud API e 360Dialog)

No Chatwoot v4.1.0, o modelo `Channel::Whatsapp` (`app/models/channel/whatsapp.rb`) suporta **exclusivamente** provedores oficiais da Meta (`PROVIDERS = %w[default whatsapp_cloud]`, sendo `default` mapeado para `Whatsapp::Providers::Whatsapp360DialogService` e `whatsapp_cloud` para `Whatsapp::Providers::WhatsappCloudService`). Não há suporte nativo ao protocolo WhatsApp Web / Baileys.

Principais componentes observados no código do Chatwoot:

- **Recebimento de Webhooks**:
  - `Webhooks::WhatsappController#process_payload` (`app/controllers/webhooks/whatsapp_controller.rb`) valida se o número está na lista `INACTIVE_WHATSAPP_NUMBERS` e enfileira `Webhooks::WhatsappEventsJob` (`app/jobs/webhooks/whatsapp_events_job.rb`), retornando `200 OK` rapidamente.
  - `WhatsappEventsJob` localiza o canal pelo `phone_number` / `phone_number_id`, verifica se o canal está ativo (`!reauthorization_required? && account.active?`) e delega para `Whatsapp::IncomingMessageWhatsappCloudService` ou `Whatsapp::IncomingMessageService`.
  - `Whatsapp::IncomingMessageBaseService` (`app/services/whatsapp/incoming_message_base_service.rb`) executa:
    1. **Separação entre status e mensagens**: se `statuses` estiver presente, atualiza `message.status` e `external_error`; se `messages` estiver presente, cria contato/conversa/mensagem.
    2. **Prevenção de duplicidade** (`app/services/whatsapp/incoming_message_service_helpers.rb`): verifica `Message.find_by(source_id: ...)` e uma trava temporária no Redis (`message_under_process?` / `cache_message_source_id_in_redis` usando `Redis::RedisKeys::MESSAGE_SOURCE_KEY`) para evitar condições de corrida entre webhooks simultâneos.
    3. **Normalização do 9º dígito brasileiro** (`processed_waid` / `normalised_brazil_mobile_number`): para números iniciados em `55`, verifica se já existe `contact_inbox` com o número normalizado (13 dígitos) antes de criar novo contato.
    4. **Respostas citadas (`in_reply_to_external_id`)**: extrai `message['context']['id']` para vincular à mensagem respondida.
    5. **Download de anexos**: baixa mídia autenticada pelos headers do provedor e anexa via ActiveStorage.
- **Envio de Mensagens**:
  - `Message` (`app/models/message.rb`) dispara `SendReplyJob` (`app/jobs/send_reply_job.rb`) em `after_create_commit` (com atraso de 2 segundos quando há anexos para aguardar o upload).
  - `Base::SendOnChannelService` (`app/services/base/send_on_channel_service.rb`) aplica a **regra anti-loop** em `invalid_message?`:
    ```ruby
    message.private? || outgoing_message_originated_from_channel? # message.source_id.present?
    ```
    Notas internas (`private: true`) e mensagens já originadas do canal (`source_id` preenchido) nunca são reenviadas.
  - `Whatsapp::SendOnWhatsappService` (`app/services/whatsapp/send_on_whatsapp_service.rb`) verifica janela de 24h (`conversation.can_reply?`) para decidir entre mensagem de sessão ou *template* HSM aprovado pela Meta.

### 1.2 Canal `Channel::Api` e a ponte Chatwoot ↔ Evolution API

Como o Chatwoot não fala Baileys, a Evolution API v2 integra-se ao Chatwoot por meio de um **Inbox do tipo API (`Channel::Api`)**:

- No Chatwoot:
  - `Channel::Api` (`app/models/channel/api.rb`) possui `identifier`, `hmac_token` e `webhook_url`.
  - `Messages::MessageBuilder` (`app/builders/messages/message_builder.rb`) permite criar mensagens com `message_type: 'incoming'` apenas em inboxes `Channel::Api` (L108).
  - `WebhookListener` (`app/listeners/webhook_listener.rb`) dispara `WebhookJob` (`deliver_api_inbox_webhooks`) para `inbox.channel.webhook_url` nos eventos `message_created`, `message_updated`, `conversation_created`, `conversation_updated` e `conversation_status_changed`.
- Na Evolution API (`src/api/integrations/chatbot/chatwoot/services/chatwoot.service.ts`):
  - **WhatsApp → Chatwoot (`eventWhatsapp`)**: escuta eventos internos (`messages.upsert`, `send.message`, `messages.delete`, `messages.edit`, `messages.read`, `connection.update`, `status.instance`), cria/atualiza contatos e conversas via `@figuro/chatwoot-sdk`, baixa mídias via `getBase64FromMediaMessage` e envia para o Chatwoot com `source_id = "WAID:" + body.key.id`. Em grupos (`@g.us`), formata o conteúdo prefixando `**+55 ... - Nome:**`.
  - **Chatwoot → WhatsApp (`receiveWebhook`)**: recebe o webhook do Chatwoot, ignora `body.private`, ignora mensagens com `source_id` iniciado por `'WAID:'` (prevenção de loop, L1445), converte Markdown do Chatwoot para formatação WhatsApp (`**` → `*`, `_` → `_`, etc.), envia via `textMessage` / `sendAttachment` (`mediaMessage` ou `audioWhatsapp`) e grava `chatwootMessageId` na tabela `Message` da Evolution.

### 1.3 O que muda com a substituição do Chatwoot

| Aspecto | Arquitetura Atual (Chatwoot + Módulo Chatwoot da Evolution) | Nova Arquitetura (Django + Evolution API v2 direta) |
| :--- | :--- | :--- |
| **Tipo de canal** | `Channel::Api` intermediado por `ChatwootService` dentro da Evolution | Integração direta com os endpoints REST v2 e Webhook nativo da Evolution |
| **Controle de templates / janela 24h** | Presente em `Channel::Whatsapp` (Meta) | **Cortar** (não existe janela de 24h nem templates HSM no Baileys) |
| **Conversão Markdown e prefixo de grupo** | Hardcoded no `ChatwootService` da Evolution (`**Telefone - Nome:**`) | Controlado pelo próprio backend/frontend (dados estruturados de participante no grupo) |
| **Gestão de instância / QR Code** | Evolution cria bot `123456` no Chatwoot para comandos `/init`, `/status` | **Cortar** (instância já existe e está conectada; app apenas monitora estado via `CONNECTION_UPDATE` e `connectionState`) |
| **Prevenção de loop** | Depende de prefixo `'WAID:'` e tabela `Message` interna da Evolution | Baseada em `key.id` único persistido no PostgreSQL do novo app + trava Redis |

---

## 2. Análise Técnica da Evolution API v2 (`2.3.8`)

### 2.1 Autenticação e pré-condições de instância

Em `src/api/guards/auth.guard.ts` e `src/api/guards/instance.guard.ts`:

- **Header obrigatório**: todas as rotas da API REST exigem o header HTTP:
  ```http
  apikey: <CHAVE_API>
  ```
- **Chave aceita**: `authGuard['apikey']` valida primeiro contra a `AUTHENTICATION.API_KEY.KEY` global (`.env` da Evolution) e, caso não coincida, consulta no banco da Evolution se `instance.token === key` para o `:instanceName` da rota.
- **Validação da instância**: `instanceExistsGuard` exige o parâmetro de rota `:instanceName` em todas as rotas de mensagem, chat, grupo e conexão (exceto `/instance/create` e `/instance/fetchInstances`).
- Como o MVP utiliza uma **instância já existente e conectada**, o app **não** deve expor ou chamar endpoints de ciclo de vida destrutivo/criação (`/instance/create`, `/instance/connect`, `/instance/logout`, `/instance/delete`).

### 2.2 Endpoints Evolution API v2 necessários

Todos os caminhos abaixo foram verificados em `src/api/routes/*.router.ts`, `src/api/controllers/*.controller.ts`, `src/api/dto/*.dto.ts` e `src/validate/*.schema.ts`.

#### 2.2.1 Envio de texto
- **Endpoint**: `POST /message/sendText/{instanceName}`
- **Headers**: `apikey`, `Content-Type: application/json`
- **Body (`SendTextDto` / `textMessageSchema`)**:
  ```json
  {
    "number": "5511999999999@s.whatsapp.net",
    "text": "Olá! Como posso ajudar?",
    "delay": 1000,
    "linkPreview": true,
    "quoted": {
      "key": {
        "id": "3EB0...",
        "remoteJid": "5511999999999@s.whatsapp.net",
        "fromMe": false
      },
      "message": { "conversation": "Mensagem original" }
    },
    "mentionsEveryOne": false,
    "mentioned": ["5511988888888"]
  }
  ```
  - Campos obrigatórios: `number` (aceita número puro ou JID `@s.whatsapp.net` / `@g.us` / `@lid`, normalizado por `createJid.ts`) e `text` (não vazio).
  - `delay` (opcional, em ms): faz `presenceSubscribe` + `sendPresenceUpdate('composing')` pelo tempo especificado antes de enviar.
  - Observação de schema: `textMessageSchema` define `everyOne`, enquanto `SendTextDto` e `whatsapp.baileys.service.ts` L2644 lêem `mentionsEveryOne`.
- **Resposta (`201 Created`)**: retorna `messageRaw` completo gerado por `prepareMessage(messageSent)`, contendo `key` (`id`, `remoteJid`, `fromMe`), `message`, `messageType`, `messageTimestamp`, `status`, `source`.

#### 2.2.2 Envio de mídia (imagem e documento; opcionalmente vídeo)
- **Endpoint**: `POST /message/sendMedia/{instanceName}`
- **Formas de envio**:
  1. `application/json` com `media` sendo **URL acessível pela Evolution** ou **string Base64 pura** (sem prefixo `data:...;base64,`, conforme validação `isBase64` em `SendMessageController.sendMedia`).
  2. `multipart/form-data` com o arquivo no campo `file` (`upload.single('file')`) e demais campos no body.
- **Campos (`SendMediaDto` / `mediaMessageSchema`)**:
  - `number` (obrigatório)
  - `mediatype` (obrigatório): `'image' | 'document' | 'video' | 'audio'`
  - `media` (obrigatório se não enviar `file` multipart): URL ou base64
  - `mimetype` (opcional, inferido por `fileName` ou `Content-Type` da URL)
  - `fileName` (obrigatório quando `mediatype === 'document'` e `media` for base64, L43 de `sendMessage.controller.ts`)
  - `caption` (opcional)
  - `delay`, `quoted`, `mentionsEveryOne`, `mentioned` (opcionais)
- **Comportamento interno relevante** (`prepareMediaMessage`, L2751-2890):
  - Quando `mediatype === 'image'`, a Evolution baixa/decodifica a imagem e converte para JPEG via `sharp(imageBuffer).jpeg().toBuffer()`, definindo `fileName ??= 'image.jpg'` e `mimetype = 'image/jpeg'`.
  - Se `media` for uma URL do próprio backend Django (volume local), a Evolution precisará conseguir resolver e baixar essa URL pela rede interna Docker (ou receber o arquivo via Base64/`multipart`, evitando dependência de URL pública para mídia).
- **Resposta (`201 Created`)**: retorna `messageRaw` com `key.id`.

#### 2.2.3 Envio de áudio (PTT / nota de voz)
- **Endpoint**: `POST /message/sendWhatsAppAudio/{instanceName}`
- **Body (`SendAudioDto` / `audioMessageSchema`)** (JSON ou `multipart/form-data` com campo `file`):
  ```json
  {
    "number": "5511999999999@s.whatsapp.net",
    "audio": "https://... ou <base64>",
    "delay": 1200,
    "encoding": true,
    "quoted": { "key": { "id": "..." } }
  }
  ```
- **Comportamento interno (`audioWhatsapp`, L3206-3247)**:
  - Por padrão (`encoding` omitido ou `true`), a Evolution converte o áudio via `ffmpeg` (ou `AUDIO_CONVERTER.API_URL`) para **OGG/Opus** (`audio/ogg; codecs=opus`, mono, 48kHz, `128k`, `-application voip`) e envia com `ptt: true` (aparece como mensagem de voz nativa no WhatsApp) e presença `'recording'`.
  - Para enviar arquivo de áudio comum (não PTT), usa-se `/message/sendMedia` com `mediatype: "audio"`.

#### 2.2.4 Grupos (metadados, lista e participantes)
- **Buscar metadados de um grupo**:
  - `GET /group/findGroupInfos/{instanceName}?groupJid={groupJid}`
  - Validação (`groupJidSchema`): `groupJid` deve casar com `^[\d-]+@g\.us$`.
  - Retorna: `{ id, subject, subjectOwner, subjectTime, pictureUrl, size, creation, owner, desc, descId, restrict, announce, participants, isCommunity, isCommunityAnnounce, linkedParent }`.
- **Listar todos os grupos participantes**:
  - `GET /group/fetchAllGroups/{instanceName}?getParticipants={true|false}`
  - `getParticipants` é query param obrigatório (`'true'` ou `'false'`).
  - Retorna array de objetos de grupo (incluindo `participants` apenas se `getParticipants=true`).
- **Listar participantes de um grupo (com nome e foto do cache/banco Evolution)**:
  - `GET /group/participants/{instanceName}?groupJid={groupJid}`
  - Retorna `{ participants: [{ id, admin, name?, imgUrl?, phoneNumber? ... }] }` enriquecido com tabela `Contact` da Evolution.

#### 2.2.5 Buscar mídia em Base64 (`getBase64FromMediaMessage`)
- **Endpoint**: `POST /chat/getBase64FromMediaMessage/{instanceName}`
- **Body (`getBase64FromMediaMessageDto`)**:
  ```json
  {
    "message": {
      "key": {
        "id": "3EB0...",
        "remoteJid": "5511999999999@s.whatsapp.net",
        "fromMe": false
      },
      "message": { "imageMessage": { "..." : "..." } }
    },
    "convertToMp4": false
  }
  ```
  - Se `message.message` não for enviado, a Evolution tenta buscar a mensagem no banco/memória pela `key` (`getMessage(m.key, true)`). Recomenda-se enviar o payload completo da mensagem recebido no webhook para não depender da persistência interna da Evolution (`DATABASE_SAVE_DATA_NEW_MESSAGE`).
  - `convertToMp4: true` converte `audioMessage` para `audio/mp4` quando desejado.
- **Resposta (`201 Created`)**:
  ```json
  {
    "mediaType": "imageMessage",
    "fileName": "3EB0....jpeg",
    "caption": "Legenda",
    "size": { "fileLength": "12345", "height": 1080, "width": 1920 },
    "mimetype": "image/jpeg",
    "base64": "/9j/4AAQ..."
  }
  ```

#### 2.2.6 Marcar mensagem como lida
- **Endpoint**: `POST /chat/markMessageAsRead/{instanceName}`
- **Body (`ReadMessageDto` / `readMessageSchema`)**:
  ```json
  {
    "readMessages": [
      {
        "id": "3EB0...",
        "fromMe": false,
        "remoteJid": "5511999999999@s.whatsapp.net"
      }
    ]
  }
  ```
- **Resposta (`201 Created`)**: `{ "message": "Read messages", "read": "success" }`.
- **Ressalva encontrada no código** (`whatsapp.baileys.service.ts` L3680): a implementação atual filtra `isJidGroup(read.remoteJid) || isPnUser(read.remoteJid)`. Caso `remoteJid` seja exclusivamente `@lid` (sem resolução prévia para `@s.whatsapp.net`), `isPnUser` retornará `false` e a chave não será enviada ao Baileys.

#### 2.2.7 Enviar presença (digitando / gravando)
- **Endpoint**: `POST /chat/sendPresence/{instanceName}`
- **Body (`SendPresenceDto` / `presenceSchema`)**:
  ```json
  {
    "number": "5511999999999@s.whatsapp.net",
    "presence": "composing",
    "delay": 3000
  }
  ```
  - Valores permitidos para `presence`: `'unavailable' | 'available' | 'composing' | 'recording' | 'paused'`.
  - `number`, `presence` e `delay` são obrigatórios no schema (`presenceSchema`, L174 de `chat.schema.ts`).
- **Atenção operacional**: no controller/serviço da Evolution (`sendPresence`, L2577-2607), o endpoint executa `await delay(data.delay)` antes de enviar `'paused'` e só então responde HTTP `201` (`{ "presence": ... }`). Por isso, **nunca** deve ser chamado sincronamente na requisição HTTP do Django; deve rodar em worker Celery com timeout acima de `delay`.

#### 2.2.8 Checar status da conexão (e dados da instância)
- **Status da conexão**: `GET /instance/connectionState/{instanceName}`
  - **Resposta (`200 OK`)**:
    ```json
    {
      "instance": {
        "instanceName": "minha-instancia",
        "state": "open"
      }
    }
    ```
    Valores possíveis de `state`: `'open'`, `'connecting'`, `'close'` (ou `'refused'` em erro de sessão).
- **Metadados da instância conectada**: `GET /instance/fetchInstances?instanceName={instanceName}`
  - **Resposta (`200 OK`)**: array com objeto da instância contendo `id`, `name`, `connectionStatus`, `ownerJid` (JID do número conectado), `profileName`, `profilePicUrl`, `number`, `integration`.

#### 2.2.9 Endpoints auxiliares úteis
- **Validar número no WhatsApp**: `POST /chat/whatsappNumbers/{instanceName}` com `{ "numbers": ["5511999999999"] }` — retorna `[{ jid, exists, number, name?, lid? }]`, útil ao iniciar conversa ativa com novo contato.
- **Buscar foto de perfil**: `POST /chat/fetchProfilePictureUrl/{instanceName}` com `{ "number": "5511999999999" }`.
- **Consultar/configurar webhook**: `GET /webhook/find/{instanceName}` e `POST /webhook/set/{instanceName}` (caso se opte por validar ou atualizar automaticamente a URL de webhook na inicialização, sujeito à confirmação com o usuário).

---

## 3. Webhooks da Evolution API v2 e Payloads Reais

### 3.1 Envelope padrão e roteamento

Em `src/api/integrations/event/webhook/webhook.controller.ts` (L93-113), todo webhook enviado pela Evolution segue o envelope:

```json
{
  "event": "messages.upsert",
  "instance": "nome-da-instancia",
  "data": {},
  "destination": "https://app.exemplo.com/webhooks/evolution",
  "date_time": "2026-12-01T12:00:00.000Z",
  "sender": "5511999999999@s.whatsapp.net",
  "server_url": "https://evo.exemplo.com",
  "apikey": "token-da-instancia-ou-null"
}
```

Pontos importantes observados no código:
1. **`webhookByEvents`**:
   - Se `false`: todos os eventos chegam via `POST` na URL base configurada.
   - Se `true`: a Evolution acrescenta o nome do evento em *kebab-case* ao final da URL (`${url}/${transformedWe}`), por exemplo: `/messages-upsert`, `/messages-update`, `/connection-update`, `/groups-upsert`, `/groups-update`, `/group-participants-update`, `/contacts-upsert`, `/contacts-update`.
   - O endpoint Django deve aceitar o modelo único (via `event` no payload) ou rotas por evento caso `webhookByEvents` esteja ativo na instância existente.
2. **Campo `apikey` no body**: `ChannelStartupService.sendDataWebhook` (L447-459) só preenche `apikey` no payload quando a variável de ambiente `AUTHENTICATION_EXPOSE_IN_FETCH_INSTANCES=true` na Evolution; caso contrário envia `apikey: null`. Portanto, **não se deve depender apenas de `body.apikey`** para autenticar webhooks.
3. **Autenticação customizada suportada pela Evolution**: `webhook.headers` permite configurar headers arbitrários na requisição de saída. Se incluir a chave especial `jwt_key`, a Evolution gera automaticamente `Authorization: Bearer <JWT>` assinado com HS256 (expiração de 10 minutos, claims `app: "evolution"`, `action: "webhook"`).
4. **Política de retry da Evolution** (`retryWebhookRequest`, L203-285):
   - Timeout padrão: `30000 ms` (`WEBHOOK_REQUEST_TIMEOUT_MS`).
   - Até `10` tentativas com *backoff* exponencial (5s até 300s) + *jitter*.
   - Códigos `[400, 401, 403, 404, 422]` **não** sofrem retry. Logo, o Django deve responder `200 OK` / `202 Accepted` rapidamente após enfileirar no Celery, e usar `401`/`403` apenas para falha de autenticação.

### 3.2 Eventos relevantes e estrutura dos payloads (`data`)

#### 1) `MESSAGES_UPSERT` (`event: "messages.upsert"`)
Emitido para mensagens recebidas (`fromMe: false`) e também para mensagens enviadas pelo próprio aparelho/WhatsApp Web (`fromMe: true`, `type: "notify"` ou `"append"`). Mensagens com erro de decriptação (`Bad MAC`, `No matching sessions`, etc.) e `protocolMessage` de edição são interceptadas antes (`MESSAGES_EDITED`).

Estrutura real de `data` (`prepareMessage` + `messages.upsert`, L1445-1483 e L4652-4703):
```json
{
  "key": {
    "remoteJid": "5511999999999@s.whatsapp.net",
    "fromMe": false,
    "id": "3EB0C7A123456789",
    "participant": "5511888888888@s.whatsapp.net",
    "remoteJidAlt": "5511999999999@s.whatsapp.net",
    "participantAlt": "5511888888888@s.whatsapp.net",
    "addressingMode": "pn"
  },
  "pushName": "Nome do Contato",
  "status": "DELIVERY_ACK",
  "message": {
    "conversation": "Olá!",
    "base64": "<opcional se webhookBase64=true>",
    "mediaUrl": "<opcional se S3 habilitado na Evolution>"
  },
  "contextInfo": {
    "stanzaId": "ID_MENSAGEM_CITADA",
    "participant": "5511888888888@s.whatsapp.net",
    "quotedMessage": { "conversation": "Texto citado" }
  },
  "messageType": "conversation",
  "messageTimestamp": 1733060000,
  "instanceId": "uuid-da-instancia",
  "source": "android"
}
```
Notas de normalização feitas pela própria Evolution em `prepareMessage`:
- `extendedTextMessage` é normalizada para `messageType: "conversation"` com `message.conversation = extendedTextMessage.text`.
- `documentWithCaptionMessage` é desembrulhada para `messageType: "documentMessage"` com `message.documentMessage`.
- Em mídia (`imageMessage`, `audioMessage`, `videoMessage`, `documentMessage`, `stickerMessage`), `message[messageType]` contém `url`, `mimetype`, `mediaKey`, `directPath`, `fileLength`, `fileName` (em documentos), `caption` (em imagem/vídeo/documento), `ptt` e `seconds` (em áudio). Se `webhookBase64` estiver ativo na Evolution, `data.message.base64` já vem preenchido (L1445-1472).

#### 2) `SEND_MESSAGE` (`event: "send.message"`)
Emitido após qualquer envio realizado pela API REST da Evolution (`sendMessageWithTyping`, L2545). O `data` tem a mesma estrutura `messageRaw` de `MESSAGES_UPSERT`, sempre com `key.fromMe = true`.

#### 3) `MESSAGES_UPDATE` (`event: "messages.update"`) e `MESSAGES_DELETE` (`event: "messages.delete"`)
Estrutura real de `data` em `MESSAGES_UPDATE` (`whatsapp.baileys.service.ts` L1613-1702):
```json
{
  "keyId": "3EB0C7A123456789",
  "remoteJid": "5511999999999@s.whatsapp.net",
  "fromMe": true,
  "participant": null,
  "status": "READ",
  "pollUpdates": null,
  "instanceId": "uuid-da-instancia"
}
```
Mapeamento de status no código (`src/utils/renderStatus.ts`):
- `0`: `ERROR`
- `1`: `PENDING`
- `2`: `SERVER_ACK` (enviada ao servidor WhatsApp)
- `3`: `DELIVERY_ACK` (entregue ao destinatário)
- `4`: `READ` (lida)
- `5`: `PLAYED` (áudio/mídia reproduzida)

Atenção: quando uma mensagem é apagada para todos (`update.message === null && update.status === undefined`, L1655-1669), a Evolution emite **`MESSAGES_DELETE`** (`event: "messages.delete"`) com `data: { id, remoteJid, fromMe, participant?, status: "DELETED" }`, e **não** `MESSAGES_UPDATE`.

#### 4) `CONNECTION_UPDATE` (`event: "connection.update"`)
Emitido nas transições de conexão (`connectionUpdate`, L350, L463, L509, L519):
```json
{
  "instance": "minha-instancia",
  "state": "open",
  "statusReason": 200,
  "wuid": "5511999999999@s.whatsapp.net",
  "profileName": "Atendimento Empresa",
  "profilePictureUrl": "https://..."
}
```
`state` assume `'open'`, `'connecting'`, `'close'` ou `'refused'`. Em `close` definitivo (deslogado/banido), também é emitido `STATUS_INSTANCE` (`event: "status.instance"`).

#### 5) `GROUPS_UPSERT` (`event: "groups.upsert"`)
Emitido quando novos grupos são descobertos/criados (`groupHandler['groups.upsert']`, L1734). `data` é um **array** de `GroupMetadata` do Baileys:
`[{ id: "120363...@g.us", subject: "Nome do Grupo", owner, creation, desc, restrict, announce, participants: [{ id, admin }] }]`.

#### 6) `GROUPS_UPDATE` / `GROUP_UPDATE` (`event: "groups.update"`)
Emitido quando nome, descrição ou configurações do grupo mudam (`groupHandler['groups.update']`, L1738). `data` é um **array** de atualizações parciais `Partial<GroupMetadata>[]` (ex.: `[{ id: "120363...@g.us", subject: "Novo Nome", desc: "..." }]`).

> **Achado crítico na Evolution v2.3.8**: em `src/api/types/wa.types.ts` (L28), o enum define `Events.GROUPS_UPDATE = 'groups.update'`. No `WebhookController.emit` (L88-89), isso é convertido para `we = 'GROUPS_UPDATE'` e `transformedWe = 'groups-update'`. Porém, em `src/api/integrations/event/event.controller.ts` (L157) e `src/config/env.config.ts` (L221, L777), a chave registrada na lista de eventos permitidos do webhook é **`GROUP_UPDATE`** (no singular)! Isso pode impedir o disparo do webhook local/global de atualização de grupo dependendo de como a instância foi configurada, exigindo validação no ambiente real (registrado em `## Dúvidas para o usuário`).

#### 7) `GROUP_PARTICIPANTS_UPDATE` (`event: "group-participants.update"`)
Emitido quando participantes entram, saem, são promovidos ou rebaixados (`groupHandler['group-participants.update']`, L1748-1810):
```json
{
  "id": "120363...@g.us",
  "action": "add",
  "participants": ["1234567890@lid"],
  "participantsData": [
    {
      "jid": "1234567890@lid",
      "phoneNumber": "5511999999999",
      "name": "Fulano",
      "imgUrl": "https://..."
    }
  ]
}
```
Se a resolução via `findParticipants` falhar, a Evolution envia o fallback apenas com `{ id, participants, action }` (sem `participantsData`).

#### 8) `CONTACTS_UPSERT` (`event: "contacts.upsert"`) e `CONTACTS_UPDATE` (`event: "contacts.update"`)
> **Armadilha identificada no código**: o formato de `data` **varia conforme a origem** dentro da Evolution:
> - Quando disparado pelos listeners de agenda do Baileys (`contactHandle`, L819, L861, L909), `data` é um **array** `[{ remoteJid, pushName, profilePicUrl, instanceId }]`.
> - Quando disparado no meio de `messages.upsert` (L1524, L1544), `data` é um **objeto único** `{ remoteJid, pushName, profilePicUrl, instanceId }`.
>
> O handler no Django deve normalizar `data` aceitando tanto `list[dict]` quanto `dict`.

#### 9) Outros eventos opcionais
- `PRESENCE_UPDATE` (`event: "presence.update"`): `{ id, presences: { "<jid>": { lastKnownPresence: "composing" | "recording" | "available" | "unavailable" } } }` — útil se desejarmos mostrar "digitando..." do cliente no frontend.
- `MESSAGES_EDITED` (`event: "messages.edited"`): edição de texto enviada pelo WhatsApp.

---

## 4. Regras Críticas: Grupos, `@lid`, `fromMe` e Prevenção de Loops

### 4.1 Identificação de grupos (`@g.us`) e participantes

- **Chat individual**: `key.remoteJid` termina em `@s.whatsapp.net` (ou `@lid` em contas com privacidade LID).
- **Grupo**: `key.remoteJid` termina em `@g.us` (ex.: `120363012345678901@g.us` ou `551199999999-1600000000@g.us`).
- **Status/Broadcast**: `key.remoteJid === "status@broadcast"` ou sufixo `@broadcast` — deve ser **ignorado** logo na entrada do webhook.
- **Newsletters/Canais**: `@newsletter` — deve ser **ignorado** se não fizer parte do escopo.
- **Autor da mensagem em grupo**:
  - `key.remoteJid` identifica o **grupo** (que no sistema corresponde ao `Contact` do tipo grupo / `Conversation` daquele grupo).
  - `key.participant` (ou `key.participantAlt` quando `addressingMode === 'lid'`) identifica o **membro remetente** dentro do grupo; `pushName` traz o nome de exibição do participante.
  - Diferente do `ChatwootService` (que concatena `**+55 ... - Nome:**` dentro do texto da mensagem), o novo backend deve armazenar o `sender_jid` e `sender_name` em metadados/campos próprios da mensagem (ou vínculo a um `Contact` de participante) para exibição limpa na interface.
  - Para manter nome e foto do grupo atualizados, ao criar conversa de grupo pela primeira vez, consultar `GET /group/findGroupInfos/{instanceName}?groupJid=...` (ou cachear `subject` e `pictureUrl`) e atualizar nos eventos `GROUPS_UPSERT` / `GROUPS_UPDATE` / `GROUP_PARTICIPANTS_UPDATE`.

### 4.2 Tratamento de JIDs `@s.whatsapp.net` e `@lid` na v2 (Baileys `7.0.0-rc.9`)

A Evolution API v2.3.8 utiliza `baileys` `7.0.0-rc.9`, onde o WhatsApp passou a adotar identificadores **LID (`@lid`, Linked ID)** em chats individuais e grupos.

Observado no código da Evolution:
1. Em `ExtendedIMessageKey` (`whatsapp.baileys.service.ts` L158-163), a chave pode conter:
   - `remoteJid`, `remoteJidAlt`, `participant`, `participantAlt`, `addressingMode` (`'lid'` ou `'pn'`).
2. Em `messages.upsert` (L1478-1480), antes de emitir o webhook:
   ```ts
   if (messageRaw.key.remoteJid?.includes('@lid') && messageRaw.key.remoteJidAlt) {
     messageRaw.key.remoteJid = messageRaw.key.remoteJidAlt;
   }
   ```
   Ou seja, quando o Baileys fornece `remoteJidAlt` (o PN `@s.whatsapp.net`), a Evolution já promove `remoteJid` para o PN no webhook `MESSAGES_UPSERT`, preservando o endereço alternativo.
3. Porém, em `contactRaw` (L1502-1518), `group-participants.update` (L1748-1800) ou casos onde `remoteJidAlt` / `participantAlt` não venha preenchido, o identificador pode chegar como `<numero>@lid`.
4. **Riscos que precisam de tratamento explícito**:
   - **Nunca extrair telefone de um JID `@lid`** assumindo que os dígitos antes de `@lid` são um número de telefone válido (LID é um ID opaco do WhatsApp, não um MSISDN).
   - Se um contato chegar inicialmente com `@lid` e depois chegar evento com `remoteJidAlt` (`@s.whatsapp.net`), deve existir capacidade de vincular/atualizar (`lid_jid` + `whatsapp_jid` + `phone_number`) para não duplicar conversas.
   - `markMessageAsRead` na Evolution (L3680) só aceita `@g.us` e `@s.whatsapp.net`; enviar `@lid` puro falha silenciosamente.

### 4.3 Mensagens enviadas pelo próprio celular (`fromMe: true`)

Quando um usuário responde diretamente pelo aparelho celular ou WhatsApp Web vinculado ao mesmo número:
- A Evolution dispara `MESSAGES_UPSERT` com `key.fromMe === true`.
- O sistema **deve** processar essa mensagem para manter o histórico da caixa de entrada fiel à realidade, gravando-a com direção `outgoing` (sem remetente atendente específico, ou marcado como enviado via dispositivo/WhatsApp) e **sem** acionar a API de envio da Evolution.
- Também chegam `SEND_MESSAGE` com `key.fromMe === true` quando o próprio sistema envia via API.

### 4.4 Prevenção de loop e duplicidade por `key.id`

Um mesmo envio originado no novo sistema pode gerar até 3 sinais diferentes:
1. Retorno HTTP síncrono `201` de `POST /message/sendText` / `sendMedia` / `sendWhatsAppAudio` contendo `data.key.id`.
2. Webhook `SEND_MESSAGE` com o mesmo `key.id`.
3. Eventual eco em `MESSAGES_UPSERT` (`fromMe: true`) com o mesmo `key.id`.

Estratégia recomendada de blindagem:
1. **Unicidade no banco**: campo `external_id` (indexado com `UNIQUE` parcial/por canal) na tabela de mensagens armazenando `key.id`.
2. **Trava de concorrência no Redis**: antes de criar uma mensagem vinda de webhook (`MESSAGES_UPSERT` ou `SEND_MESSAGE`), adquirir lock curto no Redis (`SET wa:msg:lock:{key_id} 1 NX EX 60`), equivalente ao `cache_message_source_id_in_redis` do Chatwoot.
3. **Separação clara entre criação no app e envio à Evolution**:
   - Mensagem criada pelo atendente no app nasce com `status = 'pending'`, `origin = 'panel'`, `external_id = null`, e dispara uma task Celery de envio.
   - Ao receber `201` da Evolution, a task grava `external_id = response['key']['id']` e atualiza `status = 'sent'`.
   - Para evitar corrida caso o webhook `SEND_MESSAGE` chegue *antes* da task terminar o `COMMIT` após o POST HTTP, usar uma trava/registro temporário no Redis ou atualizar via `external_id` idempotente; e nunca disparar envio outbound a partir de handlers de webhook inbound.
   - Notas internas (`is_internal=True` / `private=True`) nunca enfileiram task de envio à Evolution.

---

## 5. Proposta de Arquitetura POO em Python (Django + Celery + Channels)

Organização sugerida em um app dedicado (ex.: `apps/whatsapp/`), com responsabilidades isoladas em classes coesas e testáveis com `pytest`.

### 5.1 Estrutura de blocos e classes

```text
apps/whatsapp/
├── exceptions.py          # Hierarquia de exceções do canal WhatsApp/Evolution
├── dtos.py                # Dataclasses tipadas de entrada/saída (EvolutionMessageKey, MediaPayload, etc.)
├── jid.py                 # JidResolver: parsing/normalização de @g.us, @s.whatsapp.net, @lid
├── client.py              # EvolutionClient: cliente HTTP POO com header apikey e retry/timeouts
├── mappers.py             # MediaMapper, MessageStatusMapper, InboundMessageMapper
├── media_storage.py       # MediaDownloaderService: baixa base64 via Evolution e salva em volume local
├── security.py            # WebhookAuthenticator: validação de assinatura/headers/JWT
├── handlers/
│   ├── base.py            # BaseWebhookHandler (ABC) + WebhookEventContext
│   ├── messages.py        # MessagesUpsertHandler, SendMessageHandler, MessagesUpdateHandler, MessagesDeleteHandler
│   ├── connection.py      # ConnectionUpdateHandler
│   ├── groups.py          # GroupsUpsertHandler, GroupUpdateHandler, GroupParticipantsUpdateHandler
│   └── contacts.py        # ContactsHandler
├── dispatcher.py          # WebhookDispatcher: registro e roteamento polimórfico dos handlers
├── services.py            # OutboundWhatsAppService, ReadReceiptService, PresenceService, GroupSyncService
├── views.py               # WebhookAPIView (DRF): autentica, responde 200/202 e enfileira task Celery
└── tasks.py               # Tasks Celery (processamento de webhook, envio de mensagem, download de mídia, presença)
```

### 5.2 Esboço conceitual das interfaces e classes principais

> Nota: os trechos abaixo são esboços arquiteturais conceituais (não constituem código final de aplicação).

#### A) Cliente HTTP (`EvolutionClient` e `EvolutionClientConfig`)

```python
@dataclass(frozen=True)
class EvolutionClientConfig:
    base_url: str
    instance_name: str
    api_key: str
    timeout_seconds: float = 15.0

class EvolutionAPIError(Exception):
    def __init__(self, message: str, status_code: int | None = None, payload: dict | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.payload = payload

class EvolutionAuthError(EvolutionAPIError): ...
class EvolutionNotFoundError(EvolutionAPIError): ...
class EvolutionValidationError(EvolutionAPIError): ...

class EvolutionClient:
    """Cliente HTTP orientado a objetos para Evolution API v2.x."""

    def __init__(self, config: EvolutionClientConfig, http_client: httpx.Client | None = None) -> None:
        self._config = config
        self._http = http_client or httpx.Client(
            base_url=config.base_url.rstrip("/"),
            headers={"apikey": config.api_key, "Content-Type": "application/json"},
            timeout=config.timeout_seconds,
        )

    def send_text(self, target_jid: str, text: str, quoted_key: dict | None = None, delay_ms: int | None = None) -> dict: ...
    def send_media(self, target_jid: str, mediatype: str, media_base64_or_url: str, mimetype: str, file_name: str, caption: str | None = None, quoted_key: dict | None = None) -> dict: ...
    def send_whatsapp_audio(self, target_jid: str, audio_base64_or_url: str, encoding: bool = True, quoted_key: dict | None = None) -> dict: ...
    def get_base64_from_media_message(self, message_payload: dict, convert_to_mp4: bool = False) -> MediaBase64Result: ...
    def mark_message_as_read(self, keys: list[MessageKeyDTO]) -> dict: ...
    def send_presence(self, target_jid: str, presence: PresenceState, delay_ms: int = 3000) -> dict: ...
    def get_connection_state(self) -> ConnectionStateDTO: ...
    def fetch_instance_info(self) -> dict: ...
    def find_group_info(self, group_jid: str) -> GroupMetadataDTO: ...
    def fetch_all_groups(self, include_participants: bool = False) -> list[GroupMetadataDTO]: ...
    def find_group_participants(self, group_jid: str) -> list[GroupParticipantDTO]: ...
    def check_whatsapp_numbers(self, numbers: list[str]) -> list[dict]: ...
```

#### B) Hierarquia de Handlers e Dispatcher de Webhook

```python
@dataclass(frozen=True)
class WebhookEventContext:
    event: str          # ex.: "messages.upsert"
    instance: str
    data: dict | list
    date_time: str | None
    sender_wuid: str | None
    raw_payload: dict

class BaseWebhookHandler(ABC):
    event_names: tuple[str, ...] = ()

    def can_handle(self, event_name: str) -> bool:
        return event_name in self.event_names

    @abstractmethod
    def handle(self, ctx: WebhookEventContext) -> None:
        """Processa o evento de forma idempotente."""

class MessagesUpsertHandler(BaseWebhookHandler):
    event_names = ("messages.upsert",)
    # 1. Ignora status@broadcast, @newsletter e tipos não suportados
    # 2. Resolve JID via JidResolver (grupo @g.us vs individual, @lid -> Alt)
    # 3. Lock Redis + checagem de unicidade por key.id (trata fromMe: true sem eco)
    # 4. Cria/atualiza Contato, Grupo (via GroupSyncService se novo), Conversa e Mensagem
    # 5. Se for mídia, agenda MediaDownloadTask (ou decodifica webhookBase64)
    # 6. Publica evento no Django Channels

class SendMessageHandler(BaseWebhookHandler):
    event_names = ("send.message",)
    # Trata confirmação/idempotência por key.id para mensagens enviadas pela API

class MessagesUpdateHandler(BaseWebhookHandler):
    event_names = ("messages.update",)
    # Mapeia status (ERROR, PENDING, SERVER_ACK, DELIVERY_ACK, READ, PLAYED) e notifica Channels

class MessagesDeleteHandler(BaseWebhookHandler):
    event_names = ("messages.delete",)
    # Marca mensagem como apagada (soft-delete/flag) por key.id e notifica Channels

class ConnectionUpdateHandler(BaseWebhookHandler):
    event_names = ("connection.update",)
    # Atualiza estado da instância em cache/DB e notifica painel em tempo real via Channels

class GroupsUpsertHandler(BaseWebhookHandler):
    event_names = ("groups.upsert",)

class GroupUpdateHandler(BaseWebhookHandler):
    event_names = ("groups.update",)

class GroupParticipantsUpdateHandler(BaseWebhookHandler):
    event_names = ("group-participants.update",)

class ContactsHandler(BaseWebhookHandler):
    event_names = ("contacts.upsert", "contacts.update")
    # Normaliza payload (list | dict) e atualiza nome/avatar do contato

class WebhookDispatcher:
    def __init__(self, handlers: list[BaseWebhookHandler]) -> None:
        self._handlers = handlers

    def dispatch(self, ctx: WebhookEventContext) -> None:
        for handler in self._handlers:
            if handler.can_handle(ctx.event):
                handler.handle(ctx)
                return
        # Logar evento ignorado/não mapeado sem falhar o processamento
```

#### C) Resolução de JID, Mapeamento de Mídia e Status

- **`JidResolver`**:
  - Classifica JID em `INDIVIDUAL_PN` (`@s.whatsapp.net`), `INDIVIDUAL_LID` (`@lid`), `GROUP` (`@g.us`), `BROADCAST` (`@broadcast`), `NEWSLETTER` (`@newsletter`).
  - Extrai `chat_jid` e `participant_jid` (priorizando `remoteJidAlt` / `participantAlt` quando `addressingMode == "lid"`).
  - Isola a lógica de normalização de telefone (E.164 / regra do 9º dígito brasileiro) em método único e configurável.
- **`MediaMapper`**:
  - Mapeia `messageType` da Evolution (`imageMessage`, `audioMessage`, `documentMessage`, `documentWithCaptionMessage`, e se aplicável `videoMessage`, `stickerMessage`) para os tipos do MVP (`image`, `audio`, `document`, etc.).
  - Extrai metadados (`mimetype`, `file_name`, `caption`, `ptt`, `seconds`, `file_length`).
- **`MediaDownloaderService`**:
  - Se `message.base64` já vier no webhook (`webhookBase64=true`), decodifica diretamente; caso contrário, chama `EvolutionClient.get_base64_from_media_message(payload)`.
  - Persiste o arquivo no volume local Docker (usando `FileSystemStorage` / `FileField` do Django com caminho organizado por data/conversa/mensagem) e atualiza a mensagem + notifica via Channels.
  - Motivo de preferir `getBase64FromMediaMessage` (ou `webhookBase64`) em vez de baixar `message.url` diretamente: as URLs de mídia do WhatsApp (`mmg.whatsapp.net`) são criptografadas com `mediaKey` e exigem descriptografia via Baileys; a Evolution já entrega os bytes descriptografados.
- **`MessageStatusMapper`**:
  - Mapeia status da Evolution (`PENDING`/`SERVER_ACK` → enviado, `DELIVERY_ACK` → entregue, `READ`/`PLAYED` → lido, `ERROR` → falha) mantendo monotonicidade (evitar regredir de `READ` para `DELIVERY_ACK` caso eventos cheguem fora de ordem).

### 5.3 Fluxo ponta a ponta resumido

1. **Inbound (WhatsApp → App)**:
   `Evolution Webhook` → `WebhookAPIView` (autentica e retorna `200`) → `Celery: process_evolution_webhook_task` → `WebhookDispatcher` → `MessagesUpsertHandler` → Lock Redis + `key.id` único → persiste no PostgreSQL → (se mídia) `Celery: download_whatsapp_media_task` → salva em disco local → `Channels group_send` → Frontend Vue 3.
2. **Outbound (App → WhatsApp)**:
   `Atendente (Vue 3)` → `DRF MessageCreateView` → cria `Message` (`origin=panel`, `status=pending`) → `Channels group_send` (eco imediato) → `Celery: send_whatsapp_message_task` → `OutboundWhatsAppService` → `EvolutionClient.send_text/send_media/send_whatsapp_audio` → recebe `key.id` e grava `external_id` + `status=sent` → `Channels group_send` → atualizações subsequentes chegam via `MESSAGES_UPDATE`.

---

## Dúvidas para o usuário

Os pontos abaixo não puderam ser determinados apenas pelos repositórios de referência e dependem de confirmação do ambiente atual antes da implementação:

1. **Dados da instância Evolution API em produção**:
   - Qual é a **URL base** da Evolution API acessível a partir do container Django (rede interna Docker vs URL pública) e qual a **versão exata** em execução no servidor?
   - Qual é o **nome exato da instância** (`instanceName`) já conectada?
   - A integração usará a **Global API Key** ou o **Token específico da instância** (ambos fornecidos via `.env` do novo projeto)?
2. **Configuração atual do Webhook da Evolution API**:
   - Na instância existente, `webhookByEvents` está `true` ou `false`?
   - `webhookBase64` está `true` ou `false`? (Impacta tamanho do payload de entrada vs necessidade de chamar `getBase64FromMediaMessage`).
   - A Evolution atual usa armazenamento S3/MinIO (`S3_ENABLED=true`) ou disco/banco?
   - Podemos reconfigurar o webhook da instância via endpoint `/webhook/set/{instanceName}` durante a implantação/migração, ou devemos nos adaptar à configuração atual?
   - Quais eventos estão marcados hoje na Evolution? Em especial, verificar se `GROUPS_UPDATE` / `GROUP_UPDATE` dispara corretamente na versão em uso (há divergência entre `GROUPS_UPDATE` e `GROUP_UPDATE` no código da v2.3.8).
3. **Autenticação dos webhooks recebidos pelo Django**:
   - Qual mecanismo de segurança devemos exigir no endpoint de webhook do Django: header customizado secreto (ex.: `X-Webhook-Secret` configurado em `webhook.headers`), assinatura JWT (`jwt_key` HS256 da Evolution), validação de `apikey` no payload (requer `AUTHENTICATION_EXPOSE_IN_FETCH_INSTANCES=true`) ou restrição por rede interna Docker/IP?
4. **Identificadores `@lid` (Baileys v7 / Evolution v2.3.x)**:
   - Quando um contato ou participante de grupo chegar apenas com `@lid` (sem `remoteJidAlt`/`participantAlt` resolvido para telefone), como deve ser exibido e armazenado na interface (ex.: exibir nome/`pushName` + identificador `@lid` até que o número seja resolvido, tentar busca via `/group/participants`)?
5. **Regra do 9º dígito brasileiro (`55`)**:
   - Como o Chatwoot e a Evolution possuem lógica própria de normalização de números brasileiros (`55` + DDD + 8 ou 9 dígitos), qual padrão o novo app deve adotar para evitar contatos duplicados? Haverá migração de contatos existentes do Chatwoot?
6. **Tipos de mensagem fora do núcleo texto/imagem/áudio/documento**:
   - No MVP, como o sistema deve tratar mensagens recebidas do WhatsApp que sejam **vídeo**, **figurinha (sticker)**, **localização**, **contato (vCard)**, **reação (emoji)**, **enquete**, **mensagem editada (`MESSAGES_EDITED`)** ou **mensagem apagada para todos (`MESSAGES_DELETE`)**? (Ignorar, registrar texto de aviso "[Tipo não suportado]" ou suportar parcialmente?)
   - O atendente poderá responder citando uma mensagem específica (*reply/quoted*) e apagar mensagem enviada no WhatsApp no MVP?
7. **Mensagens `fromMe: true` enviadas pelo celular / WhatsApp Web**:
   - Quando alguém responder diretamente pelo celular conectado à mesma conta, a mensagem deve aparecer como `outgoing` na conversa correspondente do app. Caso a conversa esteja `resolvida`, essa ação pelo celular deve mantê-la resolvida ou reabri-la?
8. **Grupos do WhatsApp**:
   - O app deve permitir apenas responder em grupos existentes onde o número já participa, ou também iniciar/criar/gerenciar grupos (adicionar/remover participantes)?
   - Ao receber a primeira mensagem de um grupo ou abrir a lista, os grupos já existentes na instância devem ser sincronizados previamente via `GET /group/fetchAllGroups` ou apenas sob demanda quando houver interação?
9. **Recibos de leitura e presença (`digitando...` / `gravando...`)**:
   - Quando um atendente abrir uma conversa com mensagens não lidas, o app deve chamar `markMessageAsRead` para enviar o "tique azul" no WhatsApp, ou não enviar recibo automático?
   - Deseja enviar indicador de presença (`composing` / `recording`) para o cliente via `sendPresence` enquanto o atendente digita/grava áudio no painel, e exibir o `PRESENCE_UPDATE` do cliente na tela?
10. **Plano de corte na substituição do Chatwoot**:
    - Na virada do Chatwoot para o novo sistema, a integração `ChatwootService` da Evolution será desabilitada de uma vez e substituída pelo webhook do novo app, ou será necessário rodar em paralelo (ex.: via segundo webhook/roteamento) durante um período de testes?
