import { createPinia, setActivePinia } from "pinia";
import { createMemoryHistory, createRouter } from "vue-router";
import { beforeEach, describe, expect, it } from "vitest";
import { usePermissions } from "../composables/usePermissions.js";
import { setupRouterGuards } from "../router/index.js";
import { useAuthStore } from "../stores/auth.store.js";
import { tokenStorage } from "../services/http/httpClient.js";

describe("usePermissions and router guards", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    tokenStorage.clear();
  });

  it("usePermissions evaluates roles and route access", () => {
    const authStore = useAuthStore();
    authStore.user = { id: 1, username: "agent_1", role: "AGENT" };

    const { isAdmin, isAgent, hasRole, canAccessRoute } = usePermissions();

    expect(isAdmin.value).toBe(false);
    expect(isAgent.value).toBe(true);
    expect(hasRole("AGENT")).toBe(true);
    expect(hasRole(["ADMIN", "AGENT"])).toBe(true);
    expect(canAccessRoute({ meta: { roles: ["ADMIN"] } })).toBe(false);
    expect(canAccessRoute({ meta: { roles: ["AGENT", "ADMIN"] } })).toBe(true);
  });

  it("router guards enforce requiresAuth, guestOnly and meta.roles", async () => {
    const authStore = useAuthStore();
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        { path: "/login", name: "login", component: { template: "<div />" }, meta: { guestOnly: true } },
        { path: "/", name: "home", component: { template: "<div />" }, meta: { requiresAuth: true } },
        {
          path: "/unauthorized",
          name: "unauthorized",
          component: { template: "<div />" },
          meta: { requiresAuth: true },
        },
        {
          path: "/admin/agents",
          name: "admin-agents",
          component: { template: "<div />" },
          meta: { requiresAuth: true, roles: ["ADMIN"] },
        },
      ],
    });

    setupRouterGuards(router, () => authStore);

    // Unauthenticated user accessing requiresAuth is redirected to login
    await router.push("/");
    expect(router.currentRoute.value.name).toBe("login");

    // Authenticated AGENT cannot access ADMIN-only route
    tokenStorage.setTokens({ access: "acc", refresh: "ref" });
    authStore.accessToken = "acc";
    authStore.user = { id: 2, username: "agent_1", role: "AGENT" };

    await router.push("/admin/agents");
    expect(router.currentRoute.value.name).toBe("unauthorized");

    // Authenticated user visiting guestOnly route is redirected to home
    await router.push("/login");
    expect(router.currentRoute.value.name).toBe("home");
  });
});
