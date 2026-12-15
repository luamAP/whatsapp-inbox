import { computed, ref } from "vue";
import { defineStore } from "pinia";

export const STORAGE_KEY = "whatsapp_inbox_theme";

const VALID_THEMES = new Set(["light", "dark"]);

export const useUiStore = defineStore("ui", () => {
  const theme = ref("light");
  const isDark = computed(() => theme.value === "dark");

  function applyTheme(nextTheme) {
    const resolved = VALID_THEMES.has(nextTheme) ? nextTheme : "light";
    theme.value = resolved;

    if (typeof document !== "undefined") {
      document.documentElement.classList.toggle("dark", resolved === "dark");
    }

    if (typeof localStorage !== "undefined") {
      localStorage.setItem(STORAGE_KEY, resolved);
    }

    return resolved;
  }

  function setTheme(nextTheme) {
    return applyTheme(nextTheme);
  }

  function toggleTheme() {
    return applyTheme(theme.value === "dark" ? "light" : "dark");
  }

  function initTheme() {
    let saved = null;
    if (typeof localStorage !== "undefined") {
      saved = localStorage.getItem(STORAGE_KEY);
    }

    if (VALID_THEMES.has(saved)) {
      return applyTheme(saved);
    }

    return applyTheme("light");
  }

  return {
    theme,
    isDark,
    applyTheme,
    setTheme,
    toggleTheme,
    initTheme,
  };
});
