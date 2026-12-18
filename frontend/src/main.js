import { createApp } from "vue";
import { createPinia } from "pinia";
import App from "./App.vue";
import i18n from "./i18n";
import router, { setupRouterGuards } from "./router";
import { configureHttpClient } from "./services/http/httpClient";
import { useAuthStore } from "./stores/auth.store";
import { useUiStore } from "./stores/ui.store";
import "./assets/styles/main.css";

const app = createApp(App);
const pinia = createPinia();

app.use(pinia);
app.use(router);
app.use(i18n);

const uiStore = useUiStore(pinia);
uiStore.initTheme();

const authStore = useAuthStore(pinia);

configureHttpClient({
  onAuthFailure: () => {
    authStore.clearSession();
    if (router.currentRoute.value?.name !== "login") {
      router.push({ name: "login" });
    }
  },
});

setupRouterGuards(router, () => useAuthStore(pinia));
authStore.initSession();

app.mount("#app");
