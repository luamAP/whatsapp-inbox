# Mapa Secundário — `frontend/src/services/http/`

Voltar ao mapa pai: [`../MAP.md`](../MAP.md)

> Mapa criado automaticamente por `scripts/update_maps.py`. Descrições manuais existentes devem ser preservadas nas próximas execuções.

---

## Estrutura de `frontend/src/services/http/`

| Caminho | Tipo | Descrição |
|---|---|---|
| [`AgentService.js`](AgentService.js) | Arquivo | Serviço HTTP para gestão administrativa de atendentes (`/v1/agents/`). |
| [`ApiClient.js`](ApiClient.js) | Arquivo | Cliente Axios com `ApiError`, `authExcludedEndpoints`, refresh *single-flight*, short-circuit de inatividade e `put()`. |
| [`AuthService.js`](AuthService.js) | Arquivo | Serviço HTTP de autenticação, reset OTP, perfil, disponibilidade e configurações de sessão. |
| [`TeamService.js`](TeamService.js) | Arquivo | Serviço HTTP para equipes e vínculo de membros (`/v1/teams/`). |
| [`TokenStorage.js`](TokenStorage.js) | Arquivo | Gerenciador dual de tokens JWT (`localStorage` padrão ou `sessionStorage` com `expireOnTabClose`). |
| [`httpClient.js`](httpClient.js) | Arquivo | Instância compartilhada configurável de `ApiClient`. |
