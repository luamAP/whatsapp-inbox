import { computed, ref } from "vue";
import { defineStore } from "pinia";
import { authService } from "../services/http/AuthService";
import { tokenStorage } from "../services/http/httpClient";

export const useAuthStore = defineStore("auth", () => {
  const user = ref(null);
  const accessToken = ref(tokenStorage.getAccessToken());
  const refreshToken = ref(tokenStorage.getRefreshToken());
  const sessionPolicy = ref({
    expire_session_on_tab_close: tokenStorage.getMode() === "session",
  });
  const isLoading = ref(false);
  const authError = ref(null);

  const isAuthenticated = computed(() => Boolean(accessToken.value));
  const role = computed(() => user.value?.role || null);
  const isAdmin = computed(() => role.value === "ADMIN");
  const isAgent = computed(() => role.value === "AGENT");
  const username = computed(() => user.value?.username || null);
  const currentUsername = computed(() => user.value?.username || null);
  const availability = computed(() => user.value?.availability || "OFFLINE");

  function clearSession() {
    tokenStorage.clear();
    user.value = null;
    accessToken.value = null;
    refreshToken.value = null;
    authError.value = null;
  }

  async function login({ email, password }) {
    isLoading.value = true;
    authError.value = null;
    try {
      const data = await authService.login({ email, password });
      const expireOnTabClose = Boolean(data?.session_policy?.expire_session_on_tab_close);

      tokenStorage.setTokens(
        { access: data?.access, refresh: data?.refresh },
        { expireOnTabClose },
      );

      accessToken.value = data?.access || null;
      refreshToken.value = data?.refresh || null;
      user.value = data?.user || null;
      sessionPolicy.value = data?.session_policy || {
        expire_session_on_tab_close: expireOnTabClose,
      };

      return data;
    } catch (error) {
      authError.value = error;
      throw error;
    } finally {
      isLoading.value = false;
    }
  }

  async function logout() {
    const currentRefresh = refreshToken.value || tokenStorage.getRefreshToken();
    try {
      if (currentRefresh) {
        await authService.logout(currentRefresh);
      }
    } finally {
      clearSession();
    }
  }

  async function fetchProfile() {
    const profile = await authService.getProfile();
    user.value = profile;
    return profile;
  }

  async function initSession() {
    accessToken.value = tokenStorage.getAccessToken();
    refreshToken.value = tokenStorage.getRefreshToken();
    sessionPolicy.value = {
      expire_session_on_tab_close: tokenStorage.getMode() === "session",
    };

    if (!accessToken.value) {
      return null;
    }

    try {
      return await fetchProfile();
    } catch {
      clearSession();
      return null;
    }
  }

  async function updateAvailability(nextAvailability) {
    const updated = await authService.updateAvailability(nextAvailability);
    if (user.value) {
      user.value = {
        ...user.value,
        availability: updated?.availability ?? nextAvailability,
      };
    } else {
      user.value = updated;
    }
    return updated;
  }

  return {
    user,
    accessToken,
    refreshToken,
    sessionPolicy,
    isLoading,
    authError,
    isAuthenticated,
    role,
    isAdmin,
    isAgent,
    username,
    currentUsername,
    availability,
    login,
    logout,
    clearSession,
    fetchProfile,
    initSession,
    updateAvailability,
  };
});

export default useAuthStore;
