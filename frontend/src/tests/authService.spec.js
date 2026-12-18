import axios, { AxiosError } from "axios";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiClient } from "../services/http/ApiClient.js";
import { AuthService } from "../services/http/AuthService.js";

function makeAxiosError(config, status, data = {}) {
  return new AxiosError(
    `Request failed with status code ${status}`,
    "ERR_BAD_REQUEST",
    config,
    null,
    {
      status,
      statusText: String(status),
      headers: {},
      config,
      data,
    },
  );
}

describe("AuthService and ApiClient Etapa 2 behaviors", () => {
  let originalAdapter;

  beforeEach(() => {
    originalAdapter = axios.defaults.adapter;
  });

  afterEach(() => {
    axios.defaults.adapter = originalAdapter;
    vi.restoreAllMocks();
  });

  it("calls all AuthService endpoints with expected HTTP methods and paths", async () => {
    const calls = [];
    const mockClient = {
      get: vi.fn(async (url) => {
        calls.push(["GET", url]);
        return { ok: true };
      }),
      post: vi.fn(async (url, data) => {
        calls.push(["POST", url, data]);
        return { ok: true };
      }),
      patch: vi.fn(async (url, data) => {
        calls.push(["PATCH", url, data]);
        return { ok: true };
      }),
    };

    const service = new AuthService(mockClient);

    await service.login({ email: "a@b.com", password: "secret" });
    await service.refresh("ref-token");
    await service.logout("ref-token");
    await service.requestPasswordReset("a@b.com");
    await service.verifyPasswordResetCode({ email: "a@b.com", code: "123456" });
    await service.confirmPasswordReset({
      email: "a@b.com",
      code: "123456",
      new_password: "NewPassword123!",
    });
    await service.getProfile();
    await service.updateProfile({ display_name: "Ana" });
    await service.updateAvailability("ONLINE");
    await service.changePassword({
      current_password: "old",
      new_password: "NewPassword123!",
    });
    await service.getSecuritySettings();
    await service.updateSecuritySettings({ expire_session_on_tab_close: true });

    expect(calls.map(([m, u]) => `${m} ${u}`)).toEqual([
      "POST /v1/auth/login/",
      "POST /v1/auth/refresh/",
      "POST /v1/auth/logout/",
      "POST /v1/auth/password-reset/",
      "POST /v1/auth/password-reset/verify/",
      "POST /v1/auth/password-reset/confirm/",
      "GET /v1/profile/",
      "PATCH /v1/profile/",
      "PATCH /v1/profile/availability/",
      "POST /v1/profile/change-password/",
      "GET /v1/auth/settings/",
      "PATCH /v1/auth/settings/",
    ]);
  });

  it("does not trigger token refresh on 401 from excluded auth endpoints", async () => {
    let refreshAttempted = false;
    const onAuthFailure = vi.fn();

    axios.defaults.adapter = async (config) => {
      if (config.url?.includes("/v1/auth/refresh/")) {
        refreshAttempted = true;
      }
      throw makeAxiosError(config, 401, { code: "authentication_failed", detail: "Invalid" });
    };

    const client = new ApiClient({
      baseURL: "/api",
      getRefreshToken: () => "refresh-token",
      onAuthFailure,
    });

    await expect(
      client.post("/v1/auth/login/", { email: "a@b.com", password: "wrong" }),
    ).rejects.toThrow();
    await expect(
      client.post("/v1/auth/password-reset/verify/", { email: "a@b.com", code: "000000" }),
    ).rejects.toThrow();

    expect(refreshAttempted).toBe(false);
  });

  it("short-circuits refresh and calls onAuthFailure on session_inactivity_expired", async () => {
    let refreshAttempted = false;
    const onAuthFailure = vi.fn();

    axios.defaults.adapter = async (config) => {
      if (config.url?.includes("/v1/auth/refresh/")) {
        refreshAttempted = true;
      }
      throw makeAxiosError(config, 401, {
        code: "session_inactivity_expired",
        message: "Sessão encerrada por inatividade.",
      });
    };

    const client = new ApiClient({
      baseURL: "/api",
      getAccessToken: () => "expired-access",
      getRefreshToken: () => "refresh-token",
      onAuthFailure,
    });

    await expect(client.get("/v1/profile/")).rejects.toMatchObject({
      status: 401,
      code: "session_inactivity_expired",
    });
    expect(refreshAttempted).toBe(false);
    expect(onAuthFailure).toHaveBeenCalledTimes(1);
  });
});
