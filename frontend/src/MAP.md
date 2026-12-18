# Mapa Secundário — `frontend/src/`

Voltar ao mapa pai: [`../MAP.md`](../MAP.md)

---

## Estrutura de `frontend/src/`

| Caminho | Tipo | Descrição |
|---|---|---|
| [`main.js`](main.js) | Arquivo | Inicializa aplicação Vue 3, Pinia, Vue Router, `vue-i18n` e `uiStore.initTheme()`. |
| [`App.vue`](App.vue) | Arquivo | Shell inicial da aplicação com `RouterView`, textos i18n e alternância de tema claro/escuro. |
| `assets/styles/main.css` | Arquivo | Diretivas Tailwind e variáveis CSS semânticas em `:root` e `.dark`. |
| `config/env.js` | Arquivo | Leitura centralizada de `VITE_API_BASE_URL` e `VITE_WS_BASE_URL`. |
| [`i18n/`](i18n/MAP.md) | Pasta | Instância `vue-i18n` (`index.js`, locale padrão `pt-BR`) e dicionário `locales/pt-BR.json`. |
| `router/` | Pasta | Instância `createRouter` (`index.js`) e definição inicial de rotas (`routes.js`). |
| `services/http/ApiClient.js` | Arquivo | Cliente Axios com `ApiError`, interceptors JWT, refresh *single-flight* e `postMultipart`. |
| `stores/ui.store.js` | Arquivo | Store Pinia `useUiStore` (`STORAGE_KEY = "whatsapp_inbox_theme"`, `dark`/`light`, `document.documentElement.classList`). |
| [`tests/`](tests/MAP.md) | Pasta | Suíte `Vitest` (`10` testes): `setup.js`, `i18n.spec.js`, `ui.store.spec.js` e `apiClient.spec.js`. |
| [`assets/`](assets/MAP.md) | Pasta | Subpasta com mapa secundário local. |
| [`services/`](services/MAP.md) | Pasta | Subpasta com mapa secundário local. |
| [`composables/`](composables/) | Pasta | Subpasta do projeto. |
