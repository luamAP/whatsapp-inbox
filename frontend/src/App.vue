<script setup>
import { useI18n } from "vue-i18n";
import { useUiStore } from "./stores/ui.store";

const { t } = useI18n();
const uiStore = useUiStore();
</script>

<template>
  <main class="min-h-screen bg-bg text-text flex items-center justify-center p-6">
    <section class="w-full max-w-md rounded-xl border border-border bg-surface p-6 shadow-sm">
      <div class="flex items-center justify-between gap-4">
        <div>
          <h1 class="text-xl font-semibold text-text">{{ t("app.name") }}</h1>
          <p class="mt-1 text-sm text-text-muted">{{ t("health.ok") }}</p>
        </div>

        <button
          type="button"
          class="rounded-lg border border-border bg-surface-muted px-3 py-2 text-sm font-medium text-text hover:opacity-90 transition"
          @click="uiStore.toggleTheme()"
        >
          {{ uiStore.isDark ? t("theme.light") : t("theme.dark") }}
        </button>
      </div>
    </section>
  </main>
</template>
