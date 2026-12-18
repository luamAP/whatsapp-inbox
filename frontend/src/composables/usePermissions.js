import { computed } from "vue";
import { useAuthStore } from "../stores/auth.store";

export function usePermissions() {
  const authStore = useAuthStore();

  const isAuthenticated = computed(() => authStore.isAuthenticated);
  const role = computed(() => authStore.role);
  const isAdmin = computed(() => authStore.isAdmin);
  const isAgent = computed(() => authStore.isAgent);

  function hasRole(requiredRoles) {
    if (!requiredRoles || (Array.isArray(requiredRoles) && requiredRoles.length === 0)) {
      return true;
    }
    const allowed = Array.isArray(requiredRoles) ? requiredRoles : [requiredRoles];
    return allowed.includes(authStore.role);
  }

  function canAccessRoute(route) {
    const meta = route?.meta || {};
    if (meta.requiresAuth && !authStore.isAuthenticated) {
      return false;
    }
    if (meta.guestOnly && authStore.isAuthenticated) {
      return false;
    }
    if (meta.roles && !hasRole(meta.roles)) {
      return false;
    }
    return true;
  }

  return {
    isAuthenticated,
    role,
    isAdmin,
    isAgent,
    hasRole,
    canAccessRoute,
  };
}

export default usePermissions;
