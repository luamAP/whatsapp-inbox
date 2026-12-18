import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { useAuthStore } from "../stores/auth.store.js";
import { tokenStorage } from "../services/http/httpClient.js";
import { authService } from "../services/http/AuthService.js";

describe("auth.store", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    tokenStorage.clear();
    vi.restoreAllMocks();
  });

  it("login stores tokens according to session_policy and exposes user/role getters", async () => {
    vi.spyOn(authService, "login").mockResolvedValue({
      access: "acc-123",
      refresh: "ref-123",
      user: {
        id: 1,
        email: "admin@example.com",
        username: "admin_master",
        role: "ADMIN",
        availability: "ONLINE",
      },
      session_policy: {
        expire_session_on_tab_close: true,
        session_inactivity_timeout_minutes: 60,
      },
    });

    const store = useAuthStore();
    await store.login({ email: "admin@example.com", password: "SecretPassword123!" });

    expect(store.isAuthenticated).toBe(true);
    expect(store.isAdmin).toBe(true);
    expect(store.isAgent).toBe(false);
    expect(store.currentUsername).toBe("admin_master");
    expect(tokenStorage.getMode()).toBe("session");
    expect(tokenStorage.getAccessToken()).toBe("acc-123");
  });

  it("fetchProfile and updateAvailability update store user state", async () => {
    vi.spyOn(authService, "getProfile").mockResolvedValue({
      id: 2,
      email: "agent@example.com",
      username: "agent_joao",
      role: "AGENT",
      availability: "OFFLINE",
    });
    vi.spyOn(authService, "updateAvailability").mockResolvedValue({
      availability: "BUSY",
    });

    const store = useAuthStore();
    tokenStorage.setTokens({ access: "acc", refresh: "ref" }, { expireOnTabClose: false });

    await store.initSession();
    expect(store.isAuthenticated).toBe(true);
    expect(store.isAgent).toBe(true);
    expect(store.currentUsername).toBe("agent_joao");

    await store.updateAvailability("BUSY");
    expect(store.user.availability).toBe("BUSY");
  });

  it("logout clears tokens and resets store state", async () => {
    vi.spyOn(authService, "logout").mockResolvedValue({});
    const store = useAuthStore();
    tokenStorage.setTokens({ access: "acc", refresh: "ref" });
    store.user = { id: 1, username: "admin_master", role: "ADMIN" };

    await store.logout();

    expect(store.isAuthenticated).toBe(false);
    expect(store.user).toBeNull();
    expect(tokenStorage.getAccessToken()).toBeNull();
  });
});
