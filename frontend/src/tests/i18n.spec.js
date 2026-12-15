import { describe, expect, it } from "vitest";
import i18n from "../i18n/index.js";
import ptBR from "../i18n/locales/pt-BR.json";

describe("i18n configuration", () => {
  it("uses pt-BR as default and fallback locale", () => {
    expect(i18n.global.locale.value).toBe("pt-BR");
    expect(i18n.global.fallbackLocale.value).toBe("pt-BR");
  });

  it("loads base pt-BR translation keys", () => {
    const requiredKeys = [
      "app.name",
      "common.loading",
      "health.ok",
      "theme.dark",
      "theme.light",
      "errors.network",
      "errors.unauthorized",
    ];

    expect(ptBR).toBeDefined();
    for (const key of requiredKeys) {
      const translated = i18n.global.t(key);
      expect(translated).toBeTruthy();
      expect(translated).not.toBe(key);
    }
  });
});
