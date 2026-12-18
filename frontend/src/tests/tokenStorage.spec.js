import { beforeEach, describe, expect, it } from "vitest";
import {
  ACCESS_TOKEN_KEY,
  REFRESH_TOKEN_KEY,
  STORAGE_MODE_KEY,
  TokenStorage,
} from "../services/http/TokenStorage.js";

function createMemoryStorage() {
  const store = new Map();
  return {
    getItem: (key) => (store.has(key) ? store.get(key) : null),
    setItem: (key, value) => store.set(key, String(value)),
    removeItem: (key) => store.delete(key),
    clear: () => store.clear(),
  };
}

describe("TokenStorage", () => {
  let localStorageMock;
  let sessionStorageMock;
  let tokenStorage;

  beforeEach(() => {
    localStorageMock = createMemoryStorage();
    sessionStorageMock = createMemoryStorage();
    tokenStorage = new TokenStorage({
      localStorageImpl: localStorageMock,
      sessionStorageImpl: sessionStorageMock,
    });
  });

  it("defaults to localStorage when expireOnTabClose is false", () => {
    tokenStorage.setTokens(
      { access: "acc-local", refresh: "ref-local" },
      { expireOnTabClose: false },
    );

    expect(tokenStorage.getMode()).toBe("local");
    expect(tokenStorage.getAccessToken()).toBe("acc-local");
    expect(tokenStorage.getRefreshToken()).toBe("ref-local");
    expect(localStorageMock.getItem(ACCESS_TOKEN_KEY)).toBe("acc-local");
    expect(localStorageMock.getItem(STORAGE_MODE_KEY)).toBe("local");
    expect(sessionStorageMock.getItem(ACCESS_TOKEN_KEY)).toBeNull();
  });

  it("uses sessionStorage and clears localStorage when expireOnTabClose is true", () => {
    tokenStorage.setTokens(
      { access: "acc-local", refresh: "ref-local" },
      { expireOnTabClose: false },
    );

    tokenStorage.setTokens(
      { access: "acc-session", refresh: "ref-session" },
      { expireOnTabClose: true },
    );

    expect(tokenStorage.getMode()).toBe("session");
    expect(tokenStorage.getAccessToken()).toBe("acc-session");
    expect(tokenStorage.getRefreshToken()).toBe("ref-session");
    expect(sessionStorageMock.getItem(ACCESS_TOKEN_KEY)).toBe("acc-session");
    expect(sessionStorageMock.getItem(STORAGE_MODE_KEY)).toBe("session");
    expect(localStorageMock.getItem(ACCESS_TOKEN_KEY)).toBeNull();
    expect(localStorageMock.getItem(REFRESH_TOKEN_KEY)).toBeNull();
    expect(localStorageMock.getItem(STORAGE_MODE_KEY)).toBeNull();
  });

  it("preserves active storage mode on updateTokens during refresh", () => {
    tokenStorage.setTokens(
      { access: "acc-1", refresh: "ref-1" },
      { expireOnTabClose: true },
    );

    tokenStorage.updateTokens({ access: "acc-2", refresh: "ref-2" });

    expect(tokenStorage.getMode()).toBe("session");
    expect(tokenStorage.getAccessToken()).toBe("acc-2");
    expect(tokenStorage.getRefreshToken()).toBe("ref-2");
    expect(sessionStorageMock.getItem(ACCESS_TOKEN_KEY)).toBe("acc-2");
    expect(localStorageMock.getItem(ACCESS_TOKEN_KEY)).toBeNull();
  });

  it("clears tokens from both storages on clear()", () => {
    tokenStorage.setTokens(
      { access: "acc-session", refresh: "ref-session" },
      { expireOnTabClose: true },
    );

    tokenStorage.clear();

    expect(tokenStorage.getAccessToken()).toBeNull();
    expect(tokenStorage.getRefreshToken()).toBeNull();
    expect(sessionStorageMock.getItem(ACCESS_TOKEN_KEY)).toBeNull();
    expect(localStorageMock.getItem(ACCESS_TOKEN_KEY)).toBeNull();
  });
});
