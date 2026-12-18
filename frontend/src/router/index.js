import { createRouter, createWebHistory } from "vue-router";
import { routes } from "./routes";

export const router = createRouter({
  history: createWebHistory(),
  routes,
});

export function setupRouterGuards(targetRouter, getAuthStore) {
  targetRouter.beforeEach((to) => {
    const authStore = getAuthStore();
    const requiresAuth = Boolean(to.meta?.requiresAuth);
    const guestOnly = Boolean(to.meta?.guestOnly);
    const allowedRoles = to.meta?.roles;

    if (requiresAuth && !authStore.isAuthenticated) {
      return { name: "login", query: { redirect: to.fullPath } };
    }

    if (guestOnly && authStore.isAuthenticated) {
      return { name: "home" };
    }

    if (Array.isArray(allowedRoles) && allowedRoles.length > 0 && !allowedRoles.includes(authStore.role)) {
      return { name: "unauthorized" };
    }

    return true;
  });
}

export default router;
