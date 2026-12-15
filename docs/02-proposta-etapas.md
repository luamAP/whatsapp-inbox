# 02 — Proposta de Etapas Incrementais de Implementação (`whatsapp-inbox`)

Este documento define o plano incremental de construção do novo sistema **`whatsapp-inbox`** em `/home/luan/whatsapp-inbox`, cobrindo backend (**Python + Django + DRF + Django Channels + Redis + Celery + PostgreSQL**), integração **Evolution API v2.3.7**, frontend (**Vue 3 + Vite + Pinia + Vue Router + Tailwind CSS**), testes automatizados com **`pytest` em todas as etapas**, deploy **Docker/Nginx** e desligamento controlado da integração atual do Chatwoot.

---

## Decisões Consolidadas

As decisões abaixo incorporam integralmente as respostas do usuário em [`03-duvidas-em-aberto.md`](file:///home/luan/whatsapp-inbox/docs/03-duvidas-em-aberto.md) e as definições complementares de arquitetura:

| Tema | Decisão Consolidada | Referência (`03-duvidas`) |
|---|---|---|
| **Organização, instâncias e escala** | MVP para **uma única empresa** suportando **múltiplas instâncias** WhatsApp cadastradas pelo Admin na tela (informando o nome de uma instância **já conectada** na Evolution, sem criar instância nem QR Code), cada uma com **equipe padrão obrigatória** onde toda nova conversa entra automaticamente. Dimensionado para **20 atendentes simultâneos**. | Item 7 + defs. complementares 1 e 2 |
| **Evolution API e rede** | Evolution API **v2.3.7** (instância inicial `suporte_glpi`), autenticada pela **API Key global** via `.env`. `EVOLUTION_BASE_URL` configurável no `.env` (padrão via rede Docker externa `http://evolution_api:8080`, alternativa via host/Nginx `http://172.22.3.126:8080`). Armazenamento da Evolution é local. | Itens 1, 2 + def. complementar 4 |
| **Webhooks Evolution** | `webhookByEvents=false` e `webhookBase64=false`. O app adapta-se ao webhook existente ou reconfigura via `/webhook/set/{instanceName}` no deploy. Autenticação com **duas opções configuráveis**: rede interna Docker/IP e validação de `apikey` no body. Roteamento interno pelo campo `instance` do payload. | Item 4 |
| **Substituição do Chatwoot** | Início com **base zerada** (sem migração de histórico do Chatwoot). Testes em homologação pelo **IP da VM** enquanto o Chatwoot permanece ativo até o fim do projeto. Produção em **`seminf.wpp.luanlucas.site`** (HTTPS via Nginx). Corte direto desligando `ChatwootService` de uma vez; após a transição o Chatwoot não permanece acessível. | Itens 3, 5, 6 |
| **Autenticação e disponibilidade** | **JWT** (`access` + `refresh`, inclusive no handshake WebSocket). Admin cadastra os atendentes; fluxo **"Esqueci minha senha"** envia e-mail via **SMTP do servidor Zimbra** institucional (credenciais no `.env`). Controle de status de disponibilidade (`online`, `ocupado`, `offline`) e presença em tempo real. | Itens 8, 10 |
| **Permissões e aprovação de contatos** | **Admin** vê todas as conversas e relatórios; **atendente** vê apenas conversas das suas equipes/setores e relatórios próprios/do seu setor. Atendentes podem reatribuir conversas e criar/editar respostas rápidas. Cadastro, edição e exclusão manual de contatos por atendentes geram solicitação pendente (`PENDING_APPROVAL`) para aprovação/rejeição do Admin (ações do Admin são imediatas; contatos de mensagens recebidas e de "Nova conversa" entram direto). | Item 9 + def. complementar 3 |
| **Atendimento, equipes e status** | Atribuição **manual**. Transferência para outra equipe **mantém o atendente atual**, exigindo **justificativa interna registrada**. Status exclusivamente `Aberta`, `Pendente`, `Resolvida` (resolução apenas manual). Conversa `Resolvida` **reabre a mesma conversa** como `Aberta` em mensagem recebida ou `fromMe: true`. Contagem de não lidas compartilhada por conversa. | Itens 11, 12, 13 |
| **Notas, menções e botões** | **Notas internas na conversa** e **notas no cadastro do contato** no MVP. `@menção` a atendentes com notificação. Assinatura automática do atendente nas mensagens. Padrão *Strategy* (`InteractiveButtonStrategy`) com `ENABLE_WHATSAPP_BUTTONS=false` por padrão e **fallback automático para texto com opções numeradas** (validado na `suporte_glpi`). | Itens 14, 20 |
| **Grupos, `@lid` e leitura** | Grupos na mesma lista com **badge diferenciado**, sem restrição de resposta. Sincronização inicial de cada grupo na primeira mensagem (`findGroupInfos`). Participantes apenas como metadados (apelido `pushName` + número, sem criar contato). Gestão completa de grupos (criar, editar, participantes, `@menção` a participantes). `@lid` armazenado como vem da Evolution removendo sufixo `:device` (ex.: `:30`), sem normalização brasileira. `markMessageAsRead` **somente** quando o atendente envia mensagem. Presença (`composing`/`recording`) nos dois sentidos. | Itens 15, 16, 17, 21 |
| **Tipos de mensagem e mídia** | Vídeo e figurinha baixados e renderizados; reação, localização, vCard, enquete, edição e exclusão processados como tipos estruturados; `ciphertext`/`viewOnce` inválido gera placeholder sem quebrar worker. Suporte a `reply_to`, apagar mensagem pelo painel e "Nova conversa" sem cadastro. Mídia até **180 MB**, todas as extensões/MIMEs permitidas, I/O em **streaming (chunks)**, limpeza automática após **100 dias** via `celery beat`, áudio PTT validado (`encoding: true` → `audio/ogg; codecs=opus`). | Itens 18, 19, 20 |
| **Relatórios e Contatos** | Métricas padrão do Chatwoot em **tempo corrido 24/7** (por atendente, equipe e instância). Exportação em **CSV, Excel e PDF**. Contatos com campos `email`, `setor`, `cargo`, `observacoes` + importação/exportação CSV. | Itens 22, 23 |
| **Frontend / UX** | Exclusivamente **pt-BR** no MVP com estrutura pronta para `i18n`. **Modo escuro** obrigatório no MVP. Alertas sonoros e notificação no navegador no MVP. | Item 24 |

---

## Fora do MVP (Futuro)

- Suporte a **várias empresas (multi-tenant)** isoladas no mesmo servidor.
- **Abas separadas para grupos** na lista de conversas (no MVP os grupos usam badge diferenciado na mesma lista).
- **Multi-idioma** na interface (o MVP terá apenas pt-BR, porém já estruturado para `i18n`).

---

## Pendências de Confirmação na VM

Lista única de verificações de ambiente necessárias na VM antes/durante a implantação:

1. 🔶 **[Confirmar na VM]** Nome exato da rede Docker da Evolution (`evolutionapi_default` vs `evolution_default`) e hostname `evolution_api`, validando com `docker network ls` e `docker inspect`. *(Afeta Etapas 1, 3 e 13)*
2. 🔶 **[Confirmar na VM]** Se `AUTHENTICATION_EXPOSE_IN_FETCH_INSTANCES=true` está habilitado na Evolution para permitir a opção de autenticação de webhook via `apikey` no body. *(Afeta Etapa 3)*
3. 🔶 **[Confirmar na VM]** Se na Evolution v2.3.7 os eventos de atualização de grupo chegam via webhook (`GROUPS_UPDATE` vs `GROUP_UPDATE`); caso não cheguem, adotar sincronização via `findGroupInfos`. *(Afeta Etapas 4 e 12)*
4. 🔶 **[Confirmar na VM]** Configuração atual do webhook da instância `suporte_glpi`, para decidir entre adaptar o endpoint às regras atuais ou reconfigurar via `/webhook/set/suporte_glpi` no deploy. *(Afeta Etapas 3 e 13)*
5. 🔶 **[Confirmar na VM]** Espaço em disco disponível (`6,7 GB` livres atualmente) frente ao teto de `180 MB` por arquivo e à retenção de `100 dias`. *(Afeta Etapas 10 e 13)*
6. 🔶 **[Confirmar na VM]** Conectividade da VM com o servidor SMTP do Zimbra (host, porta e política TLS). *(Afeta Etapas 2 e 13)*
7. 🔶 **[Confirmar na VM]** Portas livres na VM para publicação de testes via IP enquanto o Chatwoot permanece ativo até o fim do projeto. *(Afeta Etapas 1 e 13)*

---

## Visão Geral das Etapas (13 Etapas)

| Etapa | Foco Principal |
|---|---|
| **Etapa 1** | Infraestrutura Docker, `celery beat`, projeto base Django + Vite e suíte `pytest` |
| **Etapa 2** | Autenticação JWT, perfis `Admin` x `Atendente`, Zimbra SMTP ("Esqueci minha senha") e disponibilidade |
| **Etapa 3** | Cliente Evolution API v2.3.7, cadastro de instâncias (com equipe padrão), webhook e monitoramento |
| **Etapa 4** | Contatos, grupos (`@g.us`), `@lid`, conversas, mensagens estruturadas, vídeo/sticker, `reply_to` e `fromMe` |
| **Etapa 5** | API REST da caixa de entrada, contatos (campos extras, CSV e fluxo `PENDING_APPROVAL`) e "Nova conversa" |
| **Etapa 6** | Tempo real com Django Channels + Redis (JWT no handshake, presença, digitando bilateral e menções) |
| **Etapa 7** | Frontend base Vue 3 + Pinia + Router + Tailwind (`i18n`-ready pt-BR, modo escuro, alertas, chat em tempo real) |
| **Etapa 8** | Atribuição manual, reatribuição, equipes/setores com justificativa na transferência e status |
| **Etapa 9** | Notas internas (conversa e contato), `@menções`, respostas rápidas (`/`), assinatura e `InteractiveButtonStrategy` |
| **Etapa 10** | Mídia local em streaming até 180 MB (imagem, áudio PTT, documento, vídeo, sticker) e limpeza `celery beat` (100 dias) |
| **Etapa 11** | Relatórios e métricas 24/7 (`ReportingEvent`), escopo Admin/Atendente e exportação CSV, Excel e PDF |
| **Etapa 12** | Gestão completa de grupos WhatsApp (criar, editar, participantes e `@menção` no envio) |
| **Etapa 13** | Deploy Docker/Nginx na VM (`seminf.wpp.luanlucas.site`), testes via IP e desligamento controlado do Chatwoot |

---

## Etapa 1 — Infraestrutura Docker, Projeto Base e Pipeline de Testes

### Objetivo
Estruturar o repositório `/home/luan/whatsapp-inbox` com ambiente Docker reproduzível dimensionado para 20 atendentes simultâneos (PostgreSQL, Redis, backend Django/ASGI, `celery_worker`, `celery_beat`, frontend Vite/Vue 3), conectado à rede Docker externa da Evolution API, com `EVOLUTION_BASE_URL` configurável via `.env`, volume Docker para mídia local, políticas de reinício automático e suíte inicial `pytest`.

- 🔶 **[Confirmar na VM]** Nome exato da rede Docker da Evolution (`evolutionapi_default` vs `evolution_default`) e hostname `evolution_api`, com `docker network ls` / `docker inspect`.
- 🔶 **[Confirmar na VM]** Portas livres na VM para publicação de testes via IP enquanto o Chatwoot continua ativo até o fim do projeto.

### Apps e Classes POO Envolvidas
- **Backend (`apps/core/`)**:
  - Módulos de settings separados (`base.py`, `development.py`, `production.py`, `test.py`) lendo `EVOLUTION_BASE_URL` (padrão `http://evolution_api:8080`, alternativa via host/Nginx `http://172.22.3.126:8080`), `EVOLUTION_API_KEY` e demais segredos via `.env`.
  - `TimeStampedModel` (classe abstrata base com `created_at`, `updated_at`).
  - `DomainError`, `ValidationDomainError`, `PermissionDeniedError` (hierarquia de exceções de domínio).
  - `BaseService` (classe abstrata encapsulando `transaction.atomic()` e registro pós-commit via `transaction.on_commit`).
  - `HealthCheckView` (endpoint `/api/health/` checando conexão com PostgreSQL e Redis).
- **Frontend (`frontend/`)**:
  - Projeto base Vue 3 + Vite + Tailwind CSS + Pinia + Vue Router + `ApiClient` esqueleto.

### Entregáveis Concretos
- `docker-compose.yml` com os serviços `db` (PostgreSQL), `redis`, `backend` (ASGI), `celery_worker`, `celery_beat` e `frontend`, todos com `restart: unless-stopped` (ou `always`) e `healthcheck` configurado, além da declaração da rede Docker externa da Evolution.
- `.env.example` documentado (sem segredos reais).
- Volume Docker dedicado mapeado para `MEDIA_ROOT` em disco local.
- Estrutura dos 7 apps Django (`core`, `accounts`, `contacts`, `conversations`, `whatsapp`, `realtime`, `reports`).
- Configuração `pytest.ini` / `pyproject.toml` (`pytest-django`, `pytest-asyncio`, `factory-boy` ou fixtures equivalentes).

### Testes Automatizados (`pytest`)
- Teste de subida das configurações Django e conexão com PostgreSQL/Redis de teste.
- Teste do endpoint `/api/health/` retornando HTTP `200` com status dos serviços e `503` simulando falha de dependência.
- Teste unitário de `BaseService` validando rollback em exceção e disparo de callback `on_commit` apenas após commit bem-sucedido.

### Critério de Aceite
- Todos os containers (`db`, `redis`, `backend`, `celery_worker`, `celery_beat`, `frontend`) sobem com `docker compose up` sem erros de migração inicial e reportam status `healthy`.
- `pytest` executa e passa 100% na suíte inicial.
- Nenhum segredo real presente no repositório; variáveis sensíveis lidas exclusivamente de `.env`.
- Os containers devem ser reiniciados/iniciados após queda de energia e erros continuos nos containers.

---

## Etapa 2 — Autenticação JWT, Perfis (`Admin` x `Atendente`), Zimbra SMTP e Disponibilidade

### Objetivo
Implementar o domínio de usuários, autenticação via JWT (`access` + `refresh`), controle de acesso estrito para **Administrador (`admin`)** e **Atendente (`agent`)**, status de disponibilidade do atendente e fluxo de recuperação de senha por e-mail via SMTP institucional do Zimbra.

- 🔶 **[Confirmar na VM]** Conectividade da VM com o servidor SMTP do Zimbra (host, porta e TLS).

### Apps e Classes POO Envolvidas
- **Backend (`apps/accounts/`)**:
  - Model `User(AbstractUser)` com `role` (`ADMIN`, `AGENT`), `display_name`, `availability` (`ONLINE`, `BUSY`, `OFFLINE`), `signature`, `ui_settings`, `is_active`.
  - Services: `AuthService` (emissão/renovação/revogação de JWT, troca de senha), `PasswordResetService` (token temporário + envio assíncrono via SMTP do Zimbra com credenciais do `.env`), `AgentManagementService` (cadastro, edição de papel, ativação/desativação realizados pelo Admin), `AvailabilityService` (atualização de `online` / `ocupado` / `offline`).
  - Permissions DRF: `IsAdminUserRole`, `IsAgentOrAdmin`, `IsSelfOrAdmin`.
  - Views/Serializers: `AuthViewSet` (`/api/v1/auth/login/`, `/refresh/`, `/logout/`, `/password-reset/`, `/password-reset/confirm/`), `AgentViewSet` (`/api/v1/agents/`), `ProfileView` (`/api/v1/profile/`).
- **Frontend (`frontend/src/services/http/` e `stores/`)**:
  - `ApiClient` (interceptor JWT + refresh automático), `AuthService`, `AgentService` e `auth.store.js`.

### Entregáveis Concretos
- Endpoints de login JWT, refresh token, logout, perfil logado (`/me`), alteração de disponibilidade e CRUD administrativo de atendentes.
- Fluxo completo de "Esqueci minha senha" enviando e-mail pelo SMTP do Zimbra (task Celery ou envio transacional com backend SMTP configurado via `.env`).
- Comando `createsuperuser` / seed inicial para o primeiro administrador.
- Matriz de permissões DRF impedindo que `agent` crie, edite ou desative usuários.

### Testes Automatizados (`pytest`)
- Testes de login JWT válido, refresh token, senha inválida, usuário inativo (`401`/`403`) e atualização de perfil/disponibilidade próprios.
- Testes de RBAC: `admin` cria/edita/desativa atendentes (`200`/`201`); `agent` recebe `403 Forbidden` ao tentar acessar gestão de atendentes.
- Testes de `PasswordResetService` com backend de e-mail em memória (`locmem`), validando token, expiração e redefinição de senha.
- Testes unitários de `AgentManagementService` (impedir que o último `admin` ativo rebaixe/desative a si mesmo).

### Critério de Aceite
- Autenticação JWT e recuperação de senha via Zimbra SMTP cobertas por testes de RBAC e fluxo completo em `pytest`.
- Nenhum fluxo de cadastro público (`signup`) exposto; apenas administradores cadastram atendentes.

---

## Etapa 3 — Cliente Evolution API v2.3.7, Instâncias com Equipe Padrão e Webhook Seguro

### Objetivo
Construir a camada OO de integração com instâncias Evolution API v2.3.7 **já existentes e conectadas** (sem criação de instância, conexão ou QR Code), permitindo que o Admin cadastre múltiplas instâncias da empresa vinculadas a uma **equipe padrão obrigatória**, receba webhooks autenticados por rede interna ou `apikey` no body e monitore o estado da conexão.

- 🔶 **[Confirmar na VM]** Nome exato da rede Docker da Evolution (`evolutionapi_default` vs `evolution_default`) e hostname `evolution_api`, com `docker network ls` / `docker inspect`.
- 🔶 **[Confirmar na VM]** Se `AUTHENTICATION_EXPOSE_IN_FETCH_INSTANCES=true` está habilitado na Evolution para a opção de autenticação via `apikey` no body.
- 🔶 **[Confirmar na VM]** Configuração atual do webhook da instância `suporte_glpi`, para decidir entre adaptar o endpoint às regras atuais ou reconfigurar via `/webhook/set/suporte_glpi` no deploy.

### Apps e Classes POO Envolvidas
- **Backend (`apps/whatsapp/`)**:
  - `EvolutionClientConfig` (dataclass imutável alimentada via `.env`: `base_url`, `api_key` global, `instance_name`) e `EvolutionClient` (métodos POO: `get_connection_state`, `fetch_instance_info`, `send_text`, `send_media`, `send_whatsapp_audio`, `get_base64_from_media_message`, `mark_message_as_read`, `send_presence`, `find_group_info`, `fetch_all_groups`, `find_group_participants`, `check_whatsapp_numbers`, `create_group`, `update_group_subject`, `update_group_description`, `update_group_picture`, `update_group_participant`, `delete_message`, `set_webhook`).
  - Hierarquia de exceções: `EvolutionAPIError`, `EvolutionAuthError`, `EvolutionNotFoundError`, `EvolutionValidationError`.
  - Model `WhatsAppInstance` (em `whatsapp` ou `conversations`): `name` (ex.: `suporte_glpi`), `display_name`, `default_team` (`FK Team`, obrigatório), `connection_status`, `owner_jid`, `is_active`.
  - Service `WhatsAppInstanceService`: cadastra/atualiza instância validando existência e estado via `GET /instance/connectionState/{instanceName}` usando a API key global (nunca chama `/instance/create`, `/connect`, `/logout` ou `/delete`).
  - `WebhookAuthenticator`: suporta **duas opções configuráveis** via `.env` — validação de IP/rede interna Docker e validação de `apikey` no body do payload.
  - `WebhookEventContext`, `BaseWebhookHandler` (ABC), `WebhookDispatcher` (roteando eventos para a `WhatsAppInstance` correspondente pelo campo `instance` do payload), `ConnectionUpdateHandler`.
  - `WebhookAPIView` (`/webhooks/evolution/`) compatível com `webhookByEvents=false` e `webhookBase64=false` + `process_evolution_webhook_task` (Celery).
  - `WhatsAppInstanceViewSet` (CRUD administrativo de instâncias já conectadas com equipe padrão + status em tempo real).

### Entregáveis Concretos
- Cliente HTTP `EvolutionClient` com `httpx`, header `apikey` global, timeouts explícitos e logs sanitizados (sem expor `apikey`).
- Cadastro administrativo de instâncias WhatsApp já conectadas, exigindo `default_team` obrigatória e validando conexão via `connectionState`.
- Endpoint de webhook respondendo `200`/`202` rapidamente após autenticação e enfileiramento assíncrono no Celery, com roteamento multi-instância pelo campo `instance` e suporte a reconfiguração opcional via `/webhook/set/{instanceName}`.

### Testes Automatizados (`pytest`)
- Testes unitários de `EvolutionClient` com transporte mockado (`httpx.MockTransport` / `respx`), cobrindo header `apikey` global, parsing de respostas `200`/`201` e exceções `EvolutionAuthError` / `EvolutionAPIError`.
- Testes de `WhatsAppInstanceService`: exige `default_team`, valida `connectionState` na Evolution mockada e impede registro sem equipe padrão.
- Testes de `WebhookAPIView`: valida ambas as opções configuráveis de autenticação (rede interna permitida/bloqueada e `apikey` no body válida/inválida → `401`/`403`) e enfileiramento no Celery.
- Testes de `WebhookDispatcher` roteando corretamente entre duas instâncias cadastradas pelo campo `instance`.

### Critério de Aceite
- Cliente, cadastro de instância e dispatcher validados 100% com mocks em `pytest`.
- Zero endpoints ou métodos que criem instância, gerem QR Code ou desconectem sessão (`/instance/create`, `/instance/connect`, `/instance/logout`, `/instance/delete`).

---

## Etapa 4 — Contatos, Grupos (`@g.us`), `@lid`, Conversas e Mensagens WhatsApp

### Objetivo
Implementar os modelos centrais de contatos, grupos do WhatsApp (`@g.us`), conversas por instância e mensagens (texto, tipos estruturados, vídeo, figurinha, `reply_to`, exclusão pelo painel e `fromMe: true`), com base zerada, entrada automática de novas conversas na equipe padrão da instância, reabertura de conversas resolvidas e blindagem contra duplicidade/loop.

- 🔶 **[Confirmar na VM]** Se na Evolution v2.3.7 os eventos de atualização de grupo chegam via webhook (`GROUPS_UPDATE` vs `GROUP_UPDATE`); caso não cheguem, utilizar sincronização via `findGroupInfos`.

### Apps e Classes POO Envolvidas
- **Backend (`apps/contacts/`)**:
  - Models: `Contact` (`name`, `phone_number`, `whatsapp_jid`, `lid_jid`, `is_group`, `avatar`, `email`, `department` [`setor`], `job_title` [`cargo`], `notes` [`observacoes`], `is_registered` [`bool`], `approval_status`, `group_metadata`, `last_activity_at`).
  - Services: `ContactResolutionService` (resolve contatos criados automaticamente por mensagem recebida ou "Nova conversa" sem cadastro prévio; normaliza `@lid` **removendo apenas o sufixo `:device`**, ex.: `74981589446749:30@lid` → `74981589446749@lid`, sem padrão de normalização brasileira), `GroupSyncService` (sincroniza metadados do grupo via `GET /group/findGroupInfos/{instanceName}` na primeira mensagem recebida).
- **Backend (`apps/conversations/`)**:
  - Models: `Conversation` (`instance` [`FK WhatsAppInstance`], `display_id` sequencial, `status`: `OPEN`/`PENDING`/`RESOLVED`, `contact`, `assignee`, `team`, `first_reply_created_at`, `waiting_since`, `last_activity_at`), `Message` (`conversation`, `direction`/`message_type`: `INCOMING`/`OUTGOING`/`ACTIVITY`, `content_type`: `TEXT`/`IMAGE`/`AUDIO`/`DOCUMENT`/`VIDEO`/`STICKER`/`REACTION`/`LOCATION`/`VCARD`/`POLL`/`UNSUPPORTED_PLACEHOLDER`, `structured_data` [`JSONField`], `is_private`, `is_deleted`, `is_edited`, `status`: `PENDING`/`SENT`/`DELIVERED`/`READ`/`FAILED`, `external_id` único, `echo_id`, `sender_user`, `sender_contact`, `participant_jid`, `participant_name`, `reply_to`).
  - Services: `ConversationLookupOrCreateService` (cria conversa atribuindo automaticamente `team = instance.default_team`; se houver conversa `RESOLVED`, **reabre a mesma conversa** como `OPEN`), `MessageInboundService`, `MessageOutboundService` (envia e aciona `mark_message_as_read` na Evolution **somente** quando o atendente envia uma mensagem), `MessageDeletionService` (apaga mensagem pelo painel chamando Evolution).
- **Backend (`apps/whatsapp/`)**:
  - `JidResolver` (classifica `@g.us`, `@s.whatsapp.net`, `@lid`, remove sufixo `:device` do `@lid`, descarta `status@broadcast` e `@newsletter`).
  - `MessageStatusMapper` (correlaciona por `key.id` / `keyId` com progressão monotônica).
  - `StructuredMessageParser` (interpreta reação, localização, vCard, enquete, edição, exclusão e trata `ciphertext`/`viewOnceMessage` inválido gerando placeholder seguro sem derrubar o worker).
  - Handlers: `MessagesUpsertHandler`, `SendMessageHandler`, `MessagesUpdateHandler`, `MessagesDeleteHandler`, `MessagesEditedHandler`, `GroupsUpsertHandler`, `GroupUpdateHandler`, `GroupParticipantsUpdateHandler`, `ContactsHandler`.
  - `OutboundWhatsAppService` + tasks Celery (`send_whatsapp_message_task`, `mark_messages_read_task`, `delete_whatsapp_message_task`).

### Entregáveis Concretos
- Migrações PostgreSQL com índice `UNIQUE` condicional em `Message.external_id` e unicidade por `(instance, contact)` na conversa reabrível.
- Lock distribuído Redis (`SET wa:msg:lock:{key_id} NX EX`) evitando duplicidade entre webhooks concorrentes (`MESSAGES_UPSERT`, `SEND_MESSAGE`, `fromMe: true`).
- Regras implementadas:
  - Participantes de grupo armazenados apenas como metadados (`participant_jid`, `participant_name` = `pushName` + número) sem criar `Contact` automático.
  - Mensagens `fromMe: true` em conversa `RESOLVED` reabrem a mesma conversa para `OPEN` e não disparam reenvio.
  - Resolução de conversas exclusivamente manual (sem scheduler de auto-resolução).
  - Recibo de leitura (`markMessageAsRead`) disparado unicamente no envio de mensagem pelo atendente.

### Testes Automatizados (`pytest`)
- Testes de idempotência: repetição de `MESSAGES_UPSERT`, `SEND_MESSAGE` e `fromMe: true` com mesmo `key.id` grava exatamente 1 `Message`.
- Testes de equipe padrão e reabertura: nova conversa cai em `instance.default_team`; mensagem recebida ou `fromMe: true` em conversa `RESOLVED` reabre a mesma conversa para `OPEN`.
- Testes de grupo `@g.us`: sincroniza via `findGroupInfos` na 1ª mensagem, armazena participante como metadado (`pushName` + número) e **não** cria registro `Contact` para participantes.
- Testes de `@lid`: `74981589446749:30@lid` é armazenado como `74981589446749@lid`, mantendo correlação por `key.id`/`keyId`.
- Testes de tipos estruturados e resiliência: reação, localização, vCard, enquete, `MESSAGES_EDITED`, `MESSAGES_DELETE`, `reply_to` e payload `ciphertext`/`viewOnce` inválido gerando placeholder sem exceção no worker.
- Testes garantindo que `markMessageAsRead` é chamado ao enviar resposta do atendente, e **não** é chamado na leitura passiva.

### Critério de Aceite
- Pipeline completo inbound e outbound (texto, `reply_to`, exclusão e tipos estruturados) validado em PostgreSQL de testes com mocks Evolution/Redis.
- Nenhuma condição de corrida, loop de envio ou falha de worker por payload `ciphertext`/`viewOnce` inválido.

---

## Etapa 5 — API REST da Caixa de Entrada, Contatos, Aprovação e CSV

### Objetivo
Expor os endpoints REST (DRF) para a caixa de entrada compartilhada com isolamento por equipes do atendente, contagem compartilhada de não lidas, "Nova conversa" sem cadastro prévio, gestão de contatos com campos completos, fluxo de solicitação/aprovação pelo Admin (`PENDING_APPROVAL`) e importação/exportação CSV de contatos.

### Apps e Classes POO Envolvidas
- **Backend (`apps/conversations/` e `apps/contacts/`)**:
  - Models (`contacts`): `ContactChangeRequest` (ou status/payload de aprovação em `Contact` para `CREATE`, `UPDATE`, `DELETE` com `status`: `PENDING_APPROVAL` | `APPROVED` | `REJECTED`, `requested_by`, `reviewed_by`, `reviewed_at`, `rejection_reason`).
  - Services:
    - `ConversationFilterService` (Admin vê todas as conversas; **atendente vê apenas conversas das suas equipes/setores**; filtros por `mine`/`unassigned`/`all`, status `open`/`pending`/`resolved`, `team_id`, `instance_id`, busca textual e ordenação).
    - `ConversationReadService` (atualiza `agent_last_seen_at` com contagem de não lidas **compartilhada por conversa**, sem acionar `markMessageAsRead` na Evolution).
    - `ConversationStatsService` (contadores respeitando visibilidade por equipe).
    - `StartConversationService` (inicia "Nova conversa" por número WhatsApp sem cadastro prévio, criando contato não cadastrado apenas com o identificador WhatsApp e vinculando à instância/equipe padrão).
    - `ContactApprovalService` (ações do Admin são imediatas; cadastro, edição ou exclusão manual solicitados por atendente criam registro `PENDING_APPROVAL` na fila para o Admin aprovar ou rejeitar).
    - `ContactCsvService` (importação e exportação CSV de contatos com `name`, `phone_number`/`whatsapp_jid`, `email`, `setor`, `cargo`, `observacoes`, respeitando aprovação quando aplicável ou restrito ao Admin conforme política de importação em massa).
  - ViewSets DRF: `ConversationViewSet`, `ConversationMessageViewSet` (paginação por cursor `before`/`after`), `ContactViewSet`, `ContactApprovalViewSet`.

### Entregáveis Concretos
- Endpoints `/api/v1/conversations/` (listagem filtrada por equipe do usuário, detalhe, `stats`, `mark-read`, `start-by-number`), `/api/v1/conversations/{id}/messages/` (paginação + envio + apagar), `/api/v1/contacts/` (com `email`, `setor`, `cargo`, `observacoes`, import/export CSV) e `/api/v1/contacts/approval-requests/` (fila de aprovação/rejeição do Admin).
- Documentação OpenAPI/Swagger gerada automaticamente via `drf-spectacular`.

### Testes Automatizados (`pytest`)
- Testes de visibilidade: atendente só visualiza/lista conversas pertencentes às equipes em que é membro; Admin visualiza todas.
- Testes de "Nova conversa": inicia conversa por número sem cadastro prévio criando contato mínimo com identificador WhatsApp.
- Testes do fluxo de aprovação (`ContactApprovalService`): atendente solicita criação/edição/exclusão → gera `PENDING_APPROVAL` sem aplicar mudança destrutiva imediata → Admin aprova (aplica alteração) ou rejeita (descarta e registra motivo); ações diretas do Admin são imediatas.
- Testes de importação/exportação CSV e paginação por cursor (`before`/`after`).

### Critério de Aceite
- Isolamento de conversas por equipe validado em todos os endpoints.
- Fila de aprovação de contatos e CSV funcionais e testados via `pytest`.

---

## Etapa 6 — Tempo Real com Django Channels + Redis

### Objetivo
Implementar a camada WebSocket bidirecional em tempo real usando Django Channels e Redis Channel Layer, autenticada por JWT no handshake, com presença online/ocupado/offline dos atendentes, indicador de digitação/gravação nos dois sentidos (`sendPresence` + `PRESENCE_UPDATE`) e eventos de notificação para `@menções`.

### Apps e Classes POO Envolvidas
- **Backend (`apps/realtime/`)**:
  - `JWTAuthMiddleware` (autenticação do handshake WebSocket via token JWT `access`, rejeitando inválidos/expirados com código `4001`/`4003`).
  - `InboxConsumer(AsyncJsonWebsocketConsumer)`: inscreve o usuário nos grupos das suas equipes (`team_<id>`), grupo pessoal (`user_<id>`) e sala global (`inbox_admins` para admins), evitando vazamento de eventos de outras equipes para atendentes; recebe `presence.heartbeat` e `typing.update` (disparando task Celery `send_presence_task` para a Evolution).
  - `PresenceTrackerService` (rastreamento no Redis dos estados `online`, `ocupado`, `offline`).
  - `PresenceWebhookHandler` (`PRESENCE_UPDATE` da Evolution convertendo `composing`/`recording` do cliente para evento `conversation.typing` no Channels).
  - `RealtimeBroadcaster`: métodos pós-commit (`on_commit`) serializando estado atualizado para `message.created`, `message.updated`, `message.deleted`, `conversation.created`, `conversation.updated`, `conversation.status_changed`, `conversation.assigned`, `team.changed`, `conversation.read`, `conversation.typing`, `presence.update`, `notification.created`, `whatsapp.connection_update`, `contact.approval_updated`.

### Entregáveis Concretos
- Roteamento ASGI (`ProtocolTypeRouter` HTTP + WebSocket em `/ws/inbox/`).
- Entrega segmentada por equipe (`team_<id>`) garantindo que atendentes recebam eventos apenas das suas equipes.
- Integração bidirecional de digitação/gravação (`sendPresence` ao digitar/gravar no painel e `PRESENCE_UPDATE` vindo do WhatsApp).

### Testes Automatizados (`pytest`)
- Testes assíncronos com `channels.testing.WebsocketCommunicator` (`pytest-asyncio`):
  - Handshake sem JWT ou com JWT expirado fecha com código terminal.
  - Handshake com JWT válido recebe `connection.ready`.
  - Evento de conversa da equipe A não é entregue a atendente pertencente apenas à equipe B, mas é entregue ao Admin e a membros da equipe A.
  - `typing.update` aciona `send_presence_task` (mock Evolution) e `PRESENCE_UPDATE` emite `conversation.typing`.
  - Evento de `@menção` emite `notification.created` no grupo `user_<id>` do mencionado.

### Critério de Aceite
- Todos os eventos em tempo real cobertos por `WebsocketCommunicator` com isolamento estrito por equipe e autenticação JWT.

---

## Etapa 7 — Frontend Base (Vue 3 + Pinia + Vue Router + Tailwind) e Chat em Tempo Real

### Objetivo
Construir a aplicação SPA em Vue 3 com arquitetura POO, estrutura preparada para `i18n` (idioma pt-BR no MVP), **modo escuro obrigatório**, alertas sonoros e notificações no navegador, badge diferenciado para grupos na lista única, chat completo em tempo real e telas de login, instâncias, contatos (incluindo fila de aprovação) e perfil.

### Apps e Classes POO Envolvidas
- **Frontend (`frontend/src/`)**:
  - `i18n/` (`pt-BR.json` + helper/instância `vue-i18n` pronta para futuros idiomas).
  - `services/http/`: `ApiClient`, `AuthService`, `ConversationService`, `MessageService`, `ContactService`, `WhatsAppInstanceService`.
  - `services/realtime/`: `WebSocketClient` (handshake JWT, reconexão exponencial com jitter e heartbeat), `ReconnectSyncService`, `EventBus`.
  - `services/media/`: `AudioAlertService` (alerta sonoro, badge no favicon e Web Notifications API).
  - `stores/`: `auth.store.js`, `conversations.store.js`, `conversationStats.store.js`, `contacts.store.js`, `instances.store.js`, `ui.store.js` (controle de modo escuro persistido), `typing.store.js`, `notifications.store.js`.
  - `views/` e `components/`: `LoginView.vue`, `ForgotPasswordView.vue`, `InboxView.vue`, `ContactsView.vue` (com importação/exportação CSV e fila `PENDING_APPROVAL` para Admin), `ContactDetailView.vue`, `ProfileView.vue` (disponibilidade, assinatura, tema escuro/claro, alertas sonoros), `WhatsAppInstancesView.vue` (cadastro de instâncias já conectadas + equipe padrão, sem QR Code), `AppSidebar.vue`, `ChatListPanel.vue`, `ConversationCard.vue` (badge diferenciado para grupos), `NewConversationModal.vue` ("Nova conversa" sem cadastro), `ConversationPanel.vue`, `MessageList.vue`, `MessageBubble.vue` (renderizando texto, `reply_to`, `fromMe`, participante de grupo como `pushName` + número, tipos estruturados reação/localização/vCard/enquete/edição/apagada e placeholder para `ciphertext`/`viewOnce`), `ReplyBox.vue`.

### Entregáveis Concretos
- SPA completa em pt-BR com suporte nativo a `i18n` e alternância funcional com **modo escuro obrigatório**.
- Lista de conversas com badge visual de grupo, contador compartilhado de não lidas, alertas sonoros e notificação no navegador.
- Tela de chat suportando envio otimista (`echo_id`), `reply_to`, exclusão de mensagem enviada, indicador "digitando/gravando" e renderização dos tipos estruturados.
- Tela administrativa de cadastro de instâncias Evolution (sem criação de instância/QR Code) e fila de aprovação de contatos.

### Testes Automatizados (`pytest` + testes frontend)
- **Backend (`pytest`)**: testes de contrato validando que payloads REST e Channels trazem `echo_id`, `is_group`, `participant_jid`, `participant_name`, `structured_data`, `content_type`, `updated_at`, `unread_count` e campos de aprovação de contato.
- **Frontend (Vitest)**: testes unitários de `WebSocketClient`, `ReconnectSyncService`, `conversations.store` (reconciliação `echo_id` e proteção `updated_at`) e alternância de tema escuro.

### Critério de Aceite
- Build Vite (`npm run build`) sem erros e suítes `pytest` + Vitest 100% verdes.
- Fluxo completo de login JWT, recuperação de senha, tema escuro, alertas, chat individual/grupo em tempo real e aprovação de contatos funcionando ponta a ponta.

---

## Etapa 8 — Atribuição Manual, Equipes/Setores e Status da Conversa

### Objetivo
Implementar a atribuição manual de conversas a atendentes (permitindo reatribuição por atendentes), gestão de equipes/setores, transferência entre equipes **mantendo o atendente atual com justificativa interna obrigatória** e transição manual de status (**Aberta**, **Pendente**, **Resolvida**).

### Apps e Classes POO Envolvidas
- **Backend (`apps/accounts/` e `apps/conversations/`)**:
  - Models: `Team`, `TeamMembership`.
  - Services:
    - `TeamManagementService` (CRUD de equipes e gestão de membros pelo Admin; impede exclusão de equipe vinculada como `default_team` de instância ativa sem substituição).
    - `ConversationAssignmentService` (`assign_agent` permitindo que atendentes reatribuam conversas; `assign_team` **mantendo o `assignee` atual** e exigindo `justification` não vazia registrada automaticamente como nota/atividade interna na conversa).
    - `ConversationStatusService` (`change_status` exclusivamente entre `OPEN`, `PENDING`, `RESOLVED`).
  - ViewSets: `TeamViewSet` (`/api/v1/teams/`), ações em `ConversationViewSet` (`/assign/`, `/transfer-team/`, `/status/`).
- **Frontend**:
  - `TeamService.js`, `AgentService.js`, `teams.store.js`, `agents.store.js`, `TeamsSettingsView.vue`, `AgentsSettingsView.vue`, `ConversationHeader.vue`, `ContactSidebar.vue`, `TransferTeamModal.vue` (campo obrigatório de justificativa interna).

### Entregáveis Concretos
- Telas administrativas de gestão de Equipes/Setores e Atendentes (restritas a `admin`).
- Modal/fluxo de transferência de equipe mantendo o atendente e exigindo justificativa registrada na linha do tempo interna.
- Controles de status (`Aberta` / `Pendente` / `Resolvida`) e atribuição com atualização em tempo real via Channels.

### Testes Automatizados (`pytest`)
- Testes de `TeamManagementService` (CRUD apenas por Admin; proteção de `default_team` em uso).
- Testes de `ConversationAssignmentService`: atendente consegue reatribuir conversa de outro atendente; transferir de equipe sem `justification` retorna `400`; transferir com `justification` mantém o `assignee`, altera `team`, cria registro interno com a justificativa e emite eventos Channels.
- Testes de `ConversationStatusService`: valida `OPEN`/`PENDING`/`RESOLVED` e rejeita status fora do escopo (ex.: `snoozed`).

### Critério de Aceite
- Todas as regras de atribuição, transferência com justificativa e mudança de status validadas por `pytest` e refletidas em tempo real no frontend.

---

## Etapa 9 — Notas Internas (Conversa e Contato), `@Menções`, Respostas Rápidas (`/`) e Botões com Strategy

### Objetivo
Implementar **Notas Internas na conversa** e **Notas no cadastro do contato**, suporte a **`@menção` de atendentes** com notificação em tempo real, **Respostas Rápidas (`/`)** gerenciáveis por Admin e Atendentes, **assinatura automática** do atendente nas mensagens enviadas e o padrão **`InteractiveButtonStrategy`** com fallback automático para texto numerado.

### Apps e Classes POO Envolvidas
- **Backend (`apps/conversations/`, `apps/contacts/`, `apps/whatsapp/`)**:
  - Models: `CannedResponse` (`short_code` único case-insensitive, `content`, `created_by`), `ContactNote` (`contact`, `author`, `content`), `MentionNotification` (registro de `@menção` em nota interna).
  - Services:
    - `CannedResponseService` (CRUD acessível a **Admin e Atendentes**; busca priorizada por prefixo).
    - `MentionParserService` (extrai `@atendente` de notas internas `is_private=True`, gera notificações e publica `notification.created` no Channels).
    - `ContactNoteService` (CRUD de notas vinculadas ao perfil do contato).
    - `MessageOutboundService` (aplica assinatura do atendente quando habilitada no perfil; bloqueia envio externo para `is_private=True`).
    - `InteractiveButtonStrategy` (ABC em `apps/whatsapp/strategies.py`) com implementações `EvolutionNativeButtonStrategy` e `NumberedTextFallbackStrategy`: lê `ENABLE_WHATSAPP_BUTTONS` (`false` por padrão no `.env`) e executa **fallback automático para texto com opções numeradas** quando a flag está `false` ou quando o envio interativo falha.
  - ViewSets: `CannedResponseViewSet`, `ContactNoteViewSet`.
- **Frontend**:
  - `CannedResponseService.js`, `cannedResponses.store.js`, `CannedResponsesView.vue`, `CannedResponseMenu.vue` (`/`), `ReplyBox.vue` (abas `Responder` | `Nota Interna`, autocomplete `@` para atendentes, preview de assinatura), `ContactSidebar.vue` / `ContactDetailView.vue` (notas do contato), sino de notificações de `@menções`.

### Entregáveis Concretos
- Notas internas na conversa (com `@menção` e notificação) + notas fixas no cadastro do contato.
- CRUD de respostas rápidas disponível para Admin e Atendentes + gatilho `/` na caixa de resposta.
- Estratégia `InteractiveButtonStrategy` operacional com `ENABLE_WHATSAPP_BUTTONS=false` e fallback numerado.

### Testes Automatizados (`pytest`)
- Teste crítico de segurança: nota interna (`is_private=True`) com `@menção` nunca chama `EvolutionClient` nem enfileira envio WhatsApp, e gera notificação no Channels apenas para o atendente mencionado.
- Testes de `ContactNoteService` e `CannedResponseService` validando acesso de Admin e Atendentes e unicidade de `short_code`.
- Testes de assinatura automática aplicada apenas em mensagens públicas enviadas pelo atendente (não em notas internas).
- Testes de `InteractiveButtonStrategy`: com `ENABLE_WHATSAPP_BUTTONS=false` envia texto estruturado numerado; com `true` e erro da Evolution faz fallback automático para texto numerado.

### Critério de Aceite
- Zero vazamento de notas internas para o WhatsApp garantido por `pytest`.
- `@menções`, notas do contato, respostas rápidas `/` e `InteractiveButtonStrategy` testados e integrados no frontend.

---

## Etapa 10 — Mídia Local em Streaming até 180 MB e Limpeza Automática (100 Dias)

### Objetivo
Implementar envio e recebimento de **imagem, áudio (PTT), documento, vídeo e figurinha (sticker)** em volume Docker local com **I/O em streaming (chunks)** suportando arquivos de até **180 MB** e todas as extensões/MIMEs, além de tarefa periódica diária no **`celery beat`** para remover mídias com mais de **100 dias**.

- 🔶 **[Confirmar na VM]** Espaço em disco (`6,7 GB` livres atualmente) frente ao limite de `180 MB` por arquivo e à retenção de `100 dias`.

### Apps e Classes POO Envolvidas
- **Backend (`apps/core/`, `apps/conversations/`, `apps/whatsapp/`)**:
  - Model `Attachment` (`message`, `file_type`: `IMAGE`/`AUDIO`/`DOCUMENT`/`VIDEO`/`STICKER`, `file`, `mime_type`, `file_name`, `file_size`, `download_status`: `PENDING`/`READY`/`FAILED`).
  - `LocalMediaStorageService`: validação do limite de **180 MB**, aceitação de **todas as extensões e MIME types** com sanitização estrita de nome de arquivo (bloqueio de path traversal) e gravação/leitura exclusivamente em **streaming (chunks)** sem carregar o arquivo inteiro em RAM.
  - `MediaRetentionService` + task periódica `cleanup_expired_media_task` agendada diariamente no **`celery beat`** removendo arquivos locais e marcando/expurgando anexos com mais de **100 dias**.
  - `MediaMapper` e `MediaDownloaderService`: chama `EvolutionClient.get_base64_from_media_message` (`webhookBase64=false`) e decodifica/grava em streaming para o volume Docker local.
  - `OutboundWhatsAppService`: envia imagem/documento/vídeo via `send_media` (em `multipart/form-data` ou streaming para evitar pico de memória) e áudio gravado via `send_whatsapp_audio` (`encoding: true` → `audio/ogg; codecs=opus`, `ptt: true`).
  - Endpoint autenticado de entrega em streaming (`StreamingHttpResponse` / Nginx `X-Accel-Redirect`).
- **Frontend**:
  - `MessageService.sendMedia` (`FormData` com barra de progresso), `AudioRecorderService.js` (gravação de voz compatível com conversão PTT da Evolution), `MediaGalleryModal.vue`, player de áudio, player de vídeo, renderização de sticker e download de documento em `MessageBubble.vue`.

### Entregáveis Concretos
- Recebimento e envio em streaming de arquivos até 180 MB (imagem, áudio PTT, documento, vídeo e sticker) persistidos em volume Docker local.
- Agendamento diário no `celery beat` para limpeza de mídias com mais de 100 dias.
- Entrega protegida de mídia exigindo usuário autenticado (sem exposição pública direta da pasta).

### Testes Automatizados (`pytest`)
- Testes de `LocalMediaStorageService` (com `tmp_path`): aceita qualquer extensão/MIME válido dentro do teto de 180 MB, rejeita acima de 180 MB (`413`/`ValidationError`), sanitiza nomes com `../` e verifica leitura/escrita em chunks.
- Testes de `MediaRetentionService` / `cleanup_expired_media_task`: remove arquivos com `created_at` > 100 dias do disco e preserva arquivos com ≤ 100 dias.
- Testes de `MediaDownloaderService` e `OutboundWhatsAppService`: download via `getBase64FromMediaMessage` mockado, envio `multipart/form-data` para `send_media` e envio de áudio via `send_whatsapp_audio` com `encoding: true`.
- Testes de proteção de acesso (requisição sem JWT recebe `401`).

### Critério de Aceite
- Upload/download em streaming validado sem carregar arquivos grandes integralmente em memória.
- Limpeza diária de 100 dias configurada no `celery beat` e verificada em `pytest`.

---

## Etapa 11 — Relatórios, Métricas 24/7 e Exportação (CSV, Excel e PDF)

### Objetivo
Registrar eventos analíticos no ciclo de atendimento e disponibilizar API e painel de relatórios seguindo as métricas padrão do Chatwoot em **tempo corrido 24/7**, com filtros por período, atendente, equipe/setor e instância, visibilidade diferenciada (**Admin vê tudo; atendente vê próprios e do seu setor**) e exportação em **CSV, Excel e PDF**.

### Apps e Classes POO Envolvidas
- **Backend (`apps/reports/`)**:
  - Model `ReportingEvent` (`event_type`: `FIRST_RESPONSE`, `REPLY_TIME`, `CONVERSATION_RESOLVED`, `duration_seconds`, `conversation`, `instance`, `agent`, `team`, `started_at`, `ended_at`).
  - `ReportingEventRecorder`: grava eventos de tempo corrido 24/7 acionado por `MessageOutboundService` (ignorando notas internas `is_private=True`) e `ConversationStatusService`.
  - Services de consulta: `LiveOverviewReportService`, `ConversationPeriodReportService`, `AgentSummaryReportService`, `TeamSummaryReportService`, `InstanceSummaryReportService` (todos aplicando escopo automático: Admin global vs Atendente restrito a si mesmo e às suas equipes).
  - Exportadores POO (`BaseReportExporter` + `CsvReportExporter`, `ExcelReportExporter`, `PdfReportExporter`).
  - Views DRF (`/api/v1/reports/overview/`, `/conversations/`, `/agents/`, `/teams/`, `/instances/`, `/export/?format=csv|xlsx|pdf`).
- **Frontend**:
  - `ReportService.js`, `reports.store.js`, `ReportsView.vue`, `LiveOverviewCards.vue`, `MetricsChart.vue`, `SummaryTable.vue`, botões de download CSV / Excel / PDF.

### Entregáveis Concretos
- Métricas padrão do Chatwoot em tempo corrido 24/7: conversas abertas/pendentes/resolvidas, volume de mensagens recebidas/enviadas, tempo médio de primeira resposta, tempo médio de resposta, tempo médio de resolução, total de resoluções e rankings por atendente, equipe e instância.
- Escopo de visualização aplicado no backend e refletido no frontend.
- Exportação funcional nos 3 formatos solicitados (**CSV**, **Excel `.xlsx`** e **PDF**).

### Testes Automatizados (`pytest`)
- Testes de `ReportingEventRecorder`: nota interna não gera `FIRST_RESPONSE`; 1ª resposta pública e resolução gravam `duration_seconds` exato em 24/7.
- Testes de escopo: atendente recebe apenas métricas próprias e das suas equipes (e erro `403` ao solicitar relatório de outro setor/atendente); Admin acessa dados globais.
- Testes dos exportadores `CsvReportExporter`, `ExcelReportExporter` e `PdfReportExporter` validando `Content-Type` e conteúdo válido gerado.

### Critério de Aceite
- Métricas, isolamento Admin x Atendente e geração dos arquivos CSV, Excel e PDF 100% validados em `pytest`.

---

## Etapa 12 — Gestão Completa de Grupos WhatsApp

### Objetivo
Implementar as operações completas de criação e administração de grupos do WhatsApp pelo painel — criar grupos, editar nome, descrição e foto, adicionar/remover/promover/rebaixar participantes — além de **`@menção` a participantes** ao enviar mensagens em grupos.

- 🔶 **[Confirmar na VM]** Se na Evolution v2.3.7 os eventos de atualização de grupo chegam via webhook (`GROUPS_UPDATE` vs `GROUP_UPDATE`); caso não cheguem, garantir atualização imediata via `findGroupInfos` após alterações pelo painel e sincronização sob demanda.

### Apps e Classes POO Envolvidas
- **Backend (`apps/whatsapp/` e `apps/contacts/`)**:
  - Extensão de `EvolutionClient` para endpoints `/group/*` da Evolution v2.3.7 (`create_group`, `update_group_subject`, `update_group_description`, `update_group_picture`, `update_group_participant` com ações `add`/`remove`/`promote`/`demote`, `find_group_participants`).
  - `GroupManagementService`: orquestra chamadas à Evolution, atualiza `group_metadata` em `Contact`, cria mensagem de `activity` na conversa do grupo e publica atualização no Channels.
  - Adaptação de `OutboundWhatsAppService` / `EvolutionClient.send_text` e `send_media` para enviar `mentioned` (lista de JIDs dos participantes citados) quando houver `@menções` no texto.
  - `GroupManagementViewSet` (`/api/v1/groups/`).
- **Frontend**:
  - `GroupService.js`, `CreateGroupModal.vue`, painel de gestão no `ContactSidebar.vue` (editar nome/descrição/foto, listar participantes com papel admin/membro, adicionar/remover/promover/rebaixar), autocomplete `@participante` no `ReplyBox.vue` quando a conversa ativa for um grupo.

### Entregáveis Concretos
- Fluxo de criação de grupo WhatsApp a partir do painel (associado à instância selecionada e equipe padrão).
- Gestão de participantes e metadados do grupo sincronizada com a Evolution API v2.
- `@menção` de participantes funcionando no envio de mensagens de grupo.

### Testes Automatizados (`pytest`)
- Testes de `GroupManagementService` com `EvolutionClient` mockado cobrindo criação de grupo, edição de nome/descrição/foto e ações `add`/`remove`/`promote`/`demote` em participantes.
- Testes de envio de mensagem em grupo com `@menção`, verificando preenchimento do array `mentioned` na chamada `sendText`/`sendMedia` para a Evolution.
- Testes garantindo que a gestão de grupo respeita a visibilidade da equipe da conversa.

### Critério de Aceite
- Criação, edição, administração de participantes e `@menção` em grupos validados via `pytest` e operacionais no frontend.

---

## Etapa 13 — Deploy Docker/Nginx na VM e Desligamento Controlado do Chatwoot

### Objetivo
Validar o sistema em ambiente de testes pelo **IP da VM** enquanto o Chatwoot atual permanece ativo, e em seguida implantar em produção no subdomínio **`seminf.wpp.luanlucas.site`** com HTTPS gerenciado pelo **Nginx**, iniciando com **base zerada** (sem migração de histórico) e desligando a integração `ChatwootService` da Evolution **de uma única vez**, deixando o Chatwoot antigo inativo após a conclusão.

- 🔶 **[Confirmar na VM]** Nome exato da rede Docker da Evolution (`evolutionapi_default` vs `evolution_default`) e hostname `evolution_api`, com `docker network ls` / `docker inspect`.
- 🔶 **[Confirmar na VM]** Configuração atual do webhook da instância `suporte_glpi` para adaptar ou reconfigurar via `/webhook/set/suporte_glpi` no corte.
- 🔶 **[Confirmar na VM]** Espaço em disco (`6,7 GB` livres atualmente) frente ao limite de `180 MB` por arquivo e à retenção de `100 dias`.
- 🔶 **[Confirmar na VM]** Conectividade da VM com o SMTP do Zimbra (host/porta/TLS).
- 🔶 **[Confirmar na VM]** Portas livres na VM para o teste via IP com o Chatwoot ainda ativo.

### Componentes e Classes Envolvidas
- **Infraestrutura (`deploy/`)**:
  - `Dockerfile` multi-stage para backend (Python slim + Daphne/Uvicorn + `celery_worker` + `celery_beat`) e frontend (build estático Vite servido pelo Nginx).
  - `docker-compose.prod.yml` com `restart: unless-stopped`, `healthcheck` em todos os serviços, rede externa da Evolution e volumes persistentes (`postgres_data`, `redis_data`, `media_data`).
  - Configuração `nginx.conf`:
    - Fase de testes: virtual host / porta no **IP da VM** sem interferir em `seminf.wpp.luanlucas.site` (que segue apontando para o Chatwoot durante os testes).
    - Produção: virtual host **`seminf.wpp.luanlucas.site`** com SSL/HTTPS gerenciado pelo Nginx, proxy reverso para `/api/`, `/webhooks/`, WebSocket `/ws/` (`Upgrade`/`Connection`), entrega protegida de mídia via `X-Accel-Redirect`, fallback SPA e **`client_max_body_size 180M`** (com folga para cabeçalhos multipart).

### Entregáveis Concretos
- Runbook de implantação em duas fases:
  1. **Homologação na VM via IP**: subir stack `whatsapp-inbox` com `pytest` verde, validar login JWT, SMTP Zimbra, WebSocket, envio/recebimento de mídia até 180 MB e criação de usuários/equipes/instâncias mantendo o Chatwoot em produção.
  2. **Virada e desligamento definitivo do Chatwoot**:
     - Apontar o webhook da instância `suporte_glpi` (e demais instâncias) para o `whatsapp-inbox`.
     - **Desligar a integração `ChatwootService` na Evolution API de uma vez** (`enabled: false`).
     - Trocar o upstream de `seminf.wpp.luanlucas.site` no Nginx para o `whatsapp-inbox` com HTTPS ativo.
     - Encerrar os containers do Chatwoot (sem mantê-lo acessível após a transição).
- Execução completa de regressão `pytest` antes do corte.

### Testes Automatizados (`pytest`)
- Execução integral de toda a suíte `pytest` contra o build final de produção (`--strict-markers` e `manage.py makemigrations --check --dry-run`).
- Smoke tests automatizados de saúde (`/api/health/`), autenticação JWT e endpoints críticos pós-subida em produção.

### Critério de Aceite
- `seminf.wpp.luanlucas.site` servindo o `whatsapp-inbox` via HTTPS pelo Nginx, WebSocket estável e `client_max_body_size` compatível com 180 MB.
- `celery_worker` e `celery_beat` ativos, reinício automático após queda de energia/falhas validado e persistência de PostgreSQL + volume de mídia confirmada.
- Instância `suporte_glpi` operando diretamente com o `whatsapp-inbox`, `ChatwootService` desligado e Chatwoot desativado após a transição.
