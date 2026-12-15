# Mapa Secundário — `frontend/`

Voltar ao mapa pai: [`../MAP.md`](../MAP.md)

---

## Estrutura de `frontend/`

| Caminho | Tipo | Descrição |
|---|---|---|
| [`Dockerfile`](Dockerfile) | Arquivo | Imagem `node:20-alpine`, instala dependências via `npm install`, expõe `5173` e executa Vite dev server. |
| [`package.json`](package.json) | Arquivo | Dependências Vue 3, Pinia, Vue Router, `vue-i18n`, Axios, Tailwind CSS, Vite e `Vitest` (`jsdom`). |
| [`vite.config.js`](vite.config.js) | Arquivo | Configuração Vite (`0.0.0.0:5173`, `usePolling`, proxy `/api` e `/ws`) e `Vitest` (`jsdom`, `setup.js`). |
| [`tailwind.config.js`](tailwind.config.js) | Arquivo | Configuração Tailwind com `darkMode: "class"` e tokens semânticos mapeados para CSS variables. |
| [`postcss.config.js`](postcss.config.js) | Arquivo | Plugins `tailwindcss` e `autoprefixer`. |
| [`index.html`](index.html) | Arquivo | Ponto de entrada HTML (`lang="pt-BR"`). |
| [`src/`](src/MAP.md) | Pasta | Código-fonte Vue 3, estilos, i18n, router, HTTP client, stores Pinia e testes `Vitest`. |
