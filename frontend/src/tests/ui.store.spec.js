import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it } from "vitest";
import { STORAGE_KEY, useUiStore } from "../stores/ui.store.js";

describe("ui.store", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
  });

  it("initializes with light theme by default", () => {
    const store = useUiStore();
    expect(STORAGE_KEY).toBe("whatsapp_inbox_theme");
    expect(store.theme).toBe("light");
    expect(store.isDark).toBe(false);
    expect(document.documentElement.classList.contains("dark")).toBe(false);
  });

  it("toggles between light and dark themes and persists in localStorage", () => {
    const store = useUiStore();

    store.toggleTheme();
    expect(store.theme).toBe("dark");
    expect(store.isDark).toBe(true);
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    expect(localStorage.getItem(STORAGE_KEY)).toBe("dark");

    store.toggleTheme();
    expect(store.theme).toBe("light");
    expect(store.isDark).toBe(false);
    expect(document.documentElement.classList.contains("dark")).toBe(false);
    expect(localStorage.getItem(STORAGE_KEY)).toBe("light");
  });

  it("setTheme applies dark and light explicitly", () => {
    const store = useUiStore();

    store.setTheme("dark");
    expect(store.isDark).toBe(true);
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    expect(localStorage.getItem(STORAGE_KEY)).toBe("dark");

    store.setTheme("light");
    expect(store.isDark).toBe(false);
    expect(document.documentElement.classList.contains("dark")).toBe(false);
    expect(localStorage.getItem(STORAGE_KEY)).toBe("light");
  });

  it("initTheme restores persisted theme from localStorage", () => {
    localStorage.setItem(STORAGE_KEY, "dark");
    const store = useUiStore();

    store.initTheme();
    expect(store.theme).toBe("dark");
    expect(store.isDark).toBe(true);
    expect(document.documentElement.classList.contains("dark")).toBe(true);
  });
});
