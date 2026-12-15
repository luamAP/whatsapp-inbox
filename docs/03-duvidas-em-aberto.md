# 03 — Dúvidas em Aberto para Definição com o Usuário (`whatsapp-inbox`)

Este documento consolida **todas as lacunas e decisões pendentes** levantadas nas análises de [Backend](file:///home/luan/whatsapp-inbox/docs/analise/backend.md), [WhatsApp / Evolution API v2](file:///home/luan/whatsapp-inbox/docs/analise/whatsapp-evolution.md) e [Frontend / Tempo Real](file:///home/luan/whatsapp-inbox/docs/analise/frontend.md), além de definições críticas de infraestrutura e negócio necessárias antes da implementação.

> **Nenhuma suposição foi feita.** Cada item abaixo precisa de definição objetiva para fechar os contratos entre backend, integração Evolution v2, frontend e deploy.

---

## 1. Infraestrutura, Deploy na VM e Dados da Evolution API v2

1. **URL interna da Evolution API e rede Docker:**
   - Qual é a **URL base** da Evolution API acessível a partir do container Django (ex.: nome do serviço/container na rede Docker interna ou URL externa)?
	R: http://172.22.3.126:8080/manager/instance/24308b71-14f0-4410-92eb-f6f5763cbf23/dashboard. O evolution_api está na rede Docker evolutionapi_default com IP 172.19.0.3 (gateway 172.19.0.1). Anexe os containers do whatsapp-index á rede externa evolution_default no docker-compose.yml, assim o backend pode usar http://evolution_api:8080.
   - Os containers do `whatsapp-inbox` entrarão na mesma rede Docker já usada pela Evolution API ou falarão via host/Nginx?
	R: Via host/Nginx
   - Qual é a **versão exata** da Evolution API v2 em execução hoje na VM?
	R: Version 2.3.7
2. **Identificação e credenciais da instância:**
   - Qual é o **nome exato da instância** (`instanceName`) já existente e conectada?
	R: suporte_glpi
   - A integração usará a **Global API Key** ou o **Token específico da instância**? *(Confirma-se que a chave/apikey será fornecida exclusivamente via arquivo `.env` no deploy, sem commit no repositório.)*
	R: Use a API global
3. **Subdomínio, HTTPS e Nginx na VM:**
   - Qual será o **subdomínio/domínio** do novo aplicativo (`whatsapp-inbox`) na VM?
	R: pode ser o mesmo do chatwoot quando fizermos a migração (seminf.wpp.luanlucas.site), mas para teste vamos usar o ip da vm
   - O certificado SSL/HTTPS será gerenciado pelo mesmo Nginx/Certbot já existente na VM? Há conflito de portas ou necessidade de manter o Chatwoot antigo acessível temporariamente em outro subdomínio/porta durante a transição?
	R: Gerencie pelo Nginx mesmo. Não a porque deixar o chatwoot acessível após a transição, mas se estiver falando em quando formos desenvolver sim, ele precisa estar ativo até a finalização do projeto.
4. **Configuração atual e autenticação do Webhook da Evolution:**
   - Na instância existente, `webhookByEvents` está `true` ou `false`?
	R: Deixe `false` por padrão, podemos usar futuramente
   - `webhookBase64` está `true` ou `false`? *(Se `false`, o backend fará download via `POST /chat/getBase64FromMediaMessage/{instanceName}`; se `true`, os webhooks já trazem `base64`, aumentando o tamanho do payload).*
	R: Deixe como `false` mesmo
   - A Evolution atual utiliza S3/MinIO (`S3_ENABLED=true`) ou armazenamento local/banco?
	R: Armazenamento local
   - Podemos reconfigurar/atualizar o webhook da instância via `/webhook/set/{instanceName}` no momento do deploy, ou o novo app deve se adaptar integralmente à configuração atual?
	R: Se for conveniente faça ele se adaptar, se não pode reconfigurar/atualizar o webhook
   - Qual método de autenticação o endpoint de webhook do Django deve validar: header secreto customizado (ex.: `X-Webhook-Secret` em `webhook.headers`), assinatura JWT (`jwt_key` HS256 nativa da Evolution), `apikey` no body (depende de `AUTHENTICATION_EXPOSE_IN_FETCH_INSTANCES=true`) ou restrição por rede interna Docker/IP?
	R: Deixe duas opções de conexão interna e via `apikey` no body
   - **Achado da Evolution v2.3.8 (`GROUPS_UPDATE` vs `GROUP_UPDATE`):** no código de referência da Evolution v2.3.8 há divergência entre o nome emitido (`GROUPS_UPDATE`) e a lista permitida (`GROUP_UPDATE`). Será necessário validar na instância real se atualizações de nome/descrição de grupos chegam via webhook ou se precisaremos de sincronização periódica/sob demanda via `findGroupInfos`.

---

## 2. Substituição do Chatwoot e Migração de Dados

5. **Migração do histórico do Chatwoot atual:**
   - Na substituição do Chatwoot, devemos **migrar o histórico** atual (contatos, conversas, mensagens, anexos em mídia, usuários/atendentes, equipes e respostas rápidas) do PostgreSQL/storage do Chatwoot para o novo sistema, ou a operação começará com **base zerada** (ou migrando apenas cadastros básicos como contatos, atendentes, equipes e respostas rápidas)?
	R: Vamos começar com a base zerada sem nenhuma informação anterior
6. **Estratégia de desligamento (Cutover):**
   - Na virada do Chatwoot para o `whatsapp-inbox`, a integração `ChatwootService` da Evolution será desabilitada de uma só vez (substituída pelo webhook do novo app), ou existe necessidade de período de convivência/testes em paralelo?
	R: Pode ser desligada de uma vez

---

## 3. Organização, Usuários, Autenticação e Permissões

7. **Modelo organizacional (Single-org vs Multi-tenancy) e escala:**
   - O sistema atenderá exclusivamente **uma única organização/empresa** e **uma única instância WhatsApp** fixa (via `.env`/registro único), ou precisa suportar múltiplas organizações ou múltiplas instâncias no futuro?
	R: No MVP apenas uma empresa que pode ter múltiplas instâncias. Futuramente escalaremos para que ele suporte várias empresas também.
   - Quantos **atendentes** simultâneos (aproximadamente) utilizarão o sistema na operação?
	R: Para o MVP coloque 20
8. **Método de autenticação e criação de contas:**
   - Para login na API/SPA e handshake do WebSocket (Django Channels), qual mecanismo prefere: **JWT (`access` + `refresh`)** ou **Sessão HTTPOnly (cookies Django)**?
	R: JWT
   - Os atendentes serão cadastrados diretamente pelo Administrador já definindo senha inicial (sem depender de SMTP), ou haverá fluxo de convite e "Esqueci minha senha" com envio de e-mail via **SMTP configurado**?
	R: Os atendentes serão cadastrados pelo Admin, mas coloque um fluxo de "Esqueci minha senha" com envio de e-mail. Para a conexão via SMTP usaremos o e-mail institucional do servidor ZIMBRA
9. **Matriz de permissões (`Admin` vs `Atendente`):**
   - Um **atendente** comum deve enxergar **todas** as conversas da caixa compartilhada (incluindo aba `Todas`, como no Chatwoot CE) ou apenas **Minhas**, **Não atribuídas** e/ou conversas das **suas equipes/setores**?
	R: Apenas as conversas das equipes ou setores em que ela está atribuída
   - Atendentes podem **reatribuir** uma conversa que já está atribuída a outro atendente, ou apenas assumir conversas não atribuídas e transferir as próprias?
	R: Podem reatribuir
   - Quem pode criar, editar e excluir **Respostas Rápidas** (`CannedResponse`): apenas **Admin** ou **Admin e Atendentes**?
	R: Admin e Atendente
   - Quem pode editar ou excluir **Contatos** (e se haverá mesclagem de contatos no MVP)?
	R: Todos podem adicionar e excluir mas precisam ser autorizadas por um Admin
   - O painel de **Relatórios** é exclusivo para **Admin**, ou atendentes também devem visualizar métricas individuais próprias?
	R: O Admin ver de todos(atendentes, setores), mas o atendente só ver os deles e do setor
 - Se um atendente cria ou exclui um contato e isso precisa de "autorização de um Admin", isso vira um fluxo de aprovação/solicitação pendente (ex.: status PENDING_APPROVAL ou fila de solicitações para o Admin aprovar/rejeitar), e não apenas uma permissão simples de 403 Forbidden.
10. **Disponibilidade do atendente:**
    - É necessário controlar status de disponibilidade do atendente (`online`, `ocupado`, `offline`) e exibir presença online em tempo real na interface?
	R: Uma boa funcionalidade, implemente isso no projeto

---

## 4. Regras de Atendimento, Equipes/Setores e Status

11. **Regras de atribuição e equipes:**
    - A atribuição de conversas a atendentes e equipes será **100% manual** no MVP ou deve existir **auto-atribuição (round-robin)** entre atendentes online da caixa/equipe?
	R: A atribuição será manual
    - Ao transferir uma conversa para outra equipe/setor, se o atendente atual não pertencer a essa equipe, o sistema deve **desatribuir o atendente automaticamente** (comportamento do `AssignmentHandler` do Chatwoot) ou mantê-lo atribuído?
	R: Manter atribuído mas com uma justificativa interna
12. **Ciclo de vida de status (`Aberta`, `Pendente`, `Resolvida`):**
    - Quando uma conversa está **Resolvida** e chega uma nova mensagem do contato, o sistema deve **reabrir a mesma conversa** automaticamente para `Aberta` ou criar uma **nova conversa**?
	R: Reabrir a mesma conversa
    - Quando alguém responde diretamente pelo aparelho celular/WhatsApp Web (`fromMe: true`) em uma conversa que estava `Resolvida`, a conversa deve permanecer `Resolvida` ou reabrir para `Aberta`?
	R: Reabrir com status `Aberta`
    - Deve existir **auto-resolução por inatividade** (ex.: fechar após X dias sem resposta) ou apenas resolução manual pelo atendente?
	R: Apenas resolução manual 
13. **Contagem de não lidas:**
    - A contagem de mensagens não lidas e a ação "marcar como não lida" devem ser **compartilhadas por conversa** (`agent_last_seen_at`, como no Chatwoot) ou **individuais por atendente**?
	R: Compartilhadas por conversa
14. **Notas internas e notas do contato:**
    - No Chatwoot há. dois recursos distintos: mensagem privada dentro da conversa (`private: true`) e notas fixadas no perfil do contato (`Note`). O MVP exige apenas **notas internas na conversa**, ou também **notas no cadastro do contato**?
	R: Coloque os dois no MVP
    - Dentro das notas internas da conversa, é necessário suportar **`@menção` a outros atendentes** com notificação, ou apenas texto livre interno?
	R: É uma boa feature, implemente as menções a outros atendentes

---

## 5. Comportamento Detalhado com Grupos do WhatsApp (`@g.us`) e Identificadores

15. **Exibição e operação em grupos:**
    - Grupos devem aparecer **misturados na mesma lista de conversas** (com ícone/badge diferenciador) ou em uma **aba/filtro separado** (ex.: `Individuais` vs `Grupos`)?
	R: Coloque um badge diferenciado no MVP. Para futuras implementações vamos evoluir para abas separadas
    - Qualquer atendente com acesso à caixa pode atender/responder em grupos, ou há restrição por perfil/equipe?
	R: Não há restrição de resposta em grupos
    - O app deve apenas **responder/acompanhar grupos existentes** em que o número já participa, ou também permitir **criar grupos e gerenciar participantes** pelo painel?
	R: Ele deve responder/acompanhar, criar, e gerenciar grupos
16. **Sincronização de grupos e participantes:**
    - Os grupos existentes devem ser sincronizados previamente na inicialização (`GET /group/fetchAllGroups`) ou apenas **sob demanda** quando chegar a primeira mensagem de cada grupo (`GET /group/findGroupInfos`)?
	R: Quando chegar a primeira mensagem de cada grupo
    - Os participantes individuais que falam dentro de um grupo devem ser cadastrados automaticamente na tela global de **Contatos**, ou armazenados apenas como metadados/remetente das mensagens do grupo (criando contato individual somente se houver conversa privada 1:1)?
	R: Armazenados como metadados, não crie usuários automaticamente eles serão manuais
    - Há necessidade de **`@menção` a participantes do grupo** ao enviar mensagem pelo painel?
	R: Sim, essa função deve estar no MVP
17. **Identificadores `@lid` e normalização brasileira (`55`):**
    - Quando um contato ou participante de grupo chegar apenas com `@lid` (sem `remoteJidAlt`/`participantAlt` resolvido para número), como o sistema deve exibi-lo na UI (ex.: `pushName` + identificador `@lid`) até eventual resolução?
	R: O nome que está no whatsapp (apelido) e o numero, igual como aparece no whastapp para números não salvos
    - Qual padrão de normalização adotar para números brasileiros (`55` + DDD + 8 ou 9 dígitos) para evitar contatos duplicados (especialmente se houver migração do histórico do Chatwoot)?
	R: Não precisa de padrão, busque como o identificador está aparecendo na Evolution depois de `@lid`
- Os webhooks/updates da v2.3.7 também trazem sufixo de dispositivo no @lid (ex.: 74981589446749:30@lid), exigindo normalização removendo :device (:30) e correlação de status pelo key.id / keyId.

---

## 6. Mídia, Retenção e Interações de Mensagem

18. **Políticas de mídia em disco local (volume Docker):**
    - Qual o **tamanho máximo** permitido por arquivo para **imagem**, **áudio** e **documento**?
	R: 180 MB
    - Quais **extensões / MIME types** são permitidos ou explicitamente bloqueados no upload?
	R: Todas as extensões / MIMEs types são permitidas
    - Existe **política de retenção/limpeza automática** de arquivos antigos no volume Docker (ou backup/arquivamento após X meses) para evitar esgotamento de disco na VM?
	R: Sim, coloque uma limpeza automática nos dados a cada 100 dias
    - Para gravação de áudio no navegador (microfone): confirmar que a conversão padrão da Evolution (`/message/sendWhatsAppAudio` com `encoding: true` via `ffmpeg`) atende aos formatos gravados pelo browser (`audio/webm` / `audio/ogg`).
	R: Você poderia fazer o teste para confirmar? Se não for possível me fale como posso ajudar
 - Recomendo que o plano use streaming (leitura/escrita em blocos/chunks, nunca arquivo.read() inteiro de 180 MB na memória) e uma task periódica (celery beat) rodando diariamente para remover arquivos com mais de 100 dias — e, se o disco da VM for pequeno, reavaliar esse teto de 180 MB.
 - O teste com POST /message/sendWhatsAppAudio/suporte_glpi (encoding: true, ffmpeg presente em /usr/bin/ffmpeg no container evolution_api) foi validado com sucesso (audio/ogg; codecs=opus, ptt: true), e ajuste o limite de tamanho/retenção caso queira adequar aos 6,7 GB livres atuais da VM.
19. **Tipos de mensagem além de texto/imagem/áudio/documento:**
    - Como o sistema deve tratar mensagens recebidas do WhatsApp que sejam **vídeo**, **figurinha (sticker)**, **localização**, **vCard (contato)**, **reação (emoji)**, **enquete**, **mensagem editada (`MESSAGES_EDITED`)** ou **mensagem apagada para todos (`MESSAGES_DELETE`)**? (Ignorar, exibir placeholder informativo como `[Vídeo não suportado]` / `[Mensagem apagada]`, ou baixar/renderizar parcialmente?)
	R: Baixar e renderizar. Para reação (emoji), localização, vCard, enquete, edição e apagar mensagem trate esses formatos como tipos estruturados de mensagem/evento, não como anexo de arquivo. Então devem aparecer na UI sendo procesado e renderizado
20. **Ações complementares no chat:**
    - O MVP deve suportar **responder citando mensagem específica (`reply_to` / `quoted`)** na leitura e no envio?
	R: Sim
    - O atendente poderá **apagar mensagem** enviada no WhatsApp pelo painel?
	R: Sim
    - O atendente poderá **iniciar uma nova conversa ativa** digitando um número WhatsApp (botão "Nova Conversa"), ou apenas responder a conversas iniciadas por mensagens recebidas?
	R: Podera iniciar uma nova conversa sem cadastro no sistema
    - Deve haver opção no perfil do atendente para **assinatura automática** nas mensagens enviadas (ex.: `*Nome:* ...`)?
	R: Sim
    - **Envio de botões interativos (`sendButtons`) na Evolution API v2.3.7:**
      R: Validado em teste prático na instância `suporte_glpi` (v2.3.7): a API empacota os botões em `viewOnceMessage -> interactiveMessage -> nativeFlowMessage`, mas o cliente WhatsApp não renderiza no celular e exibe no navegador `"Não foi possível carregar a mensagem. Use seu celular para acessá-la"`. Portanto:
      - O envio de botões nativos deve ficar **desativado por padrão** via flag de ambiente (`ENABLE_WHATSAPP_BUTTONS=false`).
      - Na camada POO (`apps/whatsapp/`), implementar padrão *Strategy* (`InteractiveButtonStrategy`) com **fallback automático para mensagem de texto estruturada com opções numeradas** sempre que a flag estiver desativada ou o envio interativo falhar.
      - No recebimento/histórico, caso chegue evento de mensagem não carregada/criptografada (`ciphertext` / `viewOnceMessage` inválido), o parser deve registrar sem quebrar o worker e exibir placeholder informativo na UI.
21. **Recibos de leitura e presença no WhatsApp:**
    - Quando o atendente abrir uma conversa com mensagens não lidas, o backend deve chamar `POST /chat/markMessageAsRead` para marcar o tique azul no WhatsApp do cliente?
	R: Não, apenas quando o atendente enviar uma mensagem aí sim o backend deve marcar o tique azul no whatsapp do cliente.
    - Deseja enviar presença (`composing` / `recording` via `POST /chat/sendPresence`) enquanto o atendente digita/grava no painel, e exibir o indicador `"digitando..."` do cliente (`PRESENCE_UPDATE`) na tela?
	R: Sim, aplique essa funcionalidade

---

## 7. Relatórios, Contatos e Frontend/UX

22. **Escopo exato dos Relatórios e Métricas:**
    - Quais métricas são obrigatórias no MVP (ex.: conversas abertas/pendentes/resolvidas, volume de mensagens recebidas/enviadas, tempo médio de primeira resposta, tempo médio de resposta, tempo médio de resolução, tabela por atendente e por equipe)?
	R: Coloque as métricas padrões do Chatwoot
    - O cálculo de tempos médios será em **tempo corrido 24/7** ou precisa de configuração de **horário comercial**?
	R: Coloque para tempo corrido 24/7
    - É necessária **exportação CSV** nos relatórios do MVP?
	R: Exportação csv, excel e pdf
23. **Campos e ações em Contatos:**
    - Além de nome, telefone/JID e avatar, quais campos são necessários no cadastro de contato (ex.: e-mail, observações)?
	R: E-mail, setor, cargo, observações.
    - Precisa de importação/exportação CSV de contatos no MVP?
	R: Sim, para que possamos atualizar e fazer backup quando necessário
24. **Interface e Experiência (Frontend):**
    - O sistema será exclusivamente em **Português (pt-BR)** (sem suporte multi-idioma)?
	R: Para MVP sim, mas futuramente vamos ampliar para multi-idioma
    - **Modo escuro (dark mode)** deve estar presente já no MVP ou apenas tema claro inicialmente?
	R: Modo escuro tem que estar presente
    - Alertas sonoros de nova mensagem e badge/notificação no navegador fazem parte do MVP?
	R: Sim, precisamos dessa funcionalidade no MVP
