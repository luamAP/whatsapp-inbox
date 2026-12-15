import { createApp } from "vue";
import { createPinia } from "pinia";
import App from "./App.vue";
import i18n from "./i18n";
import router from "./router";
import { useUiStore } from "./stores/ui.store";
import "./assets/styles/main.css";

const app = createApp(App);
const pinia = createPinia();

app.use(pinia);
app.use(router);
app.use(i18n);

const uiStore = useUiStore(pinia);
uiStore.initTheme();

app.mount("#app");
