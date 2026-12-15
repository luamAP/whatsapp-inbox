import axios, { AxiosError } from "axios";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiClient, ApiError } from "../services/http/ApiClient.js";

function getHeader(headers, name) {
  if (!headers) return undefined;
  if (typeof headers.get === "function") {
    return headers.get(name);
  }
  const lower = name.toLowerCase();
  return headers[name] ?? headers[lower];
}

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

describe("ApiClient", () => {
  let originalAdapter;

  beforeEach(() => {
    originalAdapter = axios.defaults.adapter;
  });

  afterEach(() => {
    axios.defaults.adapter = originalAdapter;
    vi.restoreAllMocks();
  });

  it("injects Authorization Bearer header when access token is available", async () => {
    let capturedAuth = null;

    axios.defaults.adapter = async (config) => {
      capturedAuth = getHeader(config.headers, "Authorization");
      return {
        data: { status: "ok" },
        status: 200,
        statusText: "OK",
        headers: {},
        config,
      };
    };

    const client = new ApiClient({
      baseURL: "/api",
      getAccessToken: () => "valid-access-token",
    });

    const response = await client.get("/health/");
    expect(capturedAuth).toBe("Bearer valid-access-token");
    expect(response).toEqual({ status: "ok" });
  });

  it("performs single-flight token refresh on concurrent 401 responses", async () => {
    let accessToken = "expired-token";
    let refreshCalls = 0;
    const retriedAuthHeaders = [];

    const onTokensUpdated = vi.fn(({ access }) => {
      accessToken = access;
    });
    const onAuthFailure = vi.fn();

    axios.defaults.adapter = async (config) => {
      if (config.url?.includes("/auth/refresh/")) {
        refreshCalls += 1;
        await new Promise((resolve) => setTimeout(resolve, 15));
        return {
          data: { access: "fresh-access-token", refresh: "fresh-refresh-token" },
          status: 200,
          statusText: "OK",
          headers: {},
          config,
        };
      }

      const auth = getHeader(config.headers, "Authorization");
      if (auth === "Bearer expired-token") {
        throw makeAxiosError(config, 401, { detail: "Token expired" });
      }

      retriedAuthHeaders.push(auth);
      return {
        data: { ok: true, url: config.url },
        status: 200,
        statusText: "OK",
        headers: {},
        config,
      };
    };

    const client = new ApiClient({
      baseURL: "/api",
      getAccessToken: () => accessToken,
      getRefreshToken: () => "valid-refresh-token",
      onTokensUpdated,
      onAuthFailure,
    });

    const results = await Promise.all([
      client.get("/resource-1/"),
      client.get("/resource-2/"),
      client.get("/resource-3/"),
    ]);

    expect(refreshCalls).toBe(1);
    expect(onTokensUpdated).toHaveBeenCalledTimes(1);
    expect(onAuthFailure).not.toHaveBeenCalled();
    expect(retriedAuthHeaders).toEqual([
      "Bearer fresh-access-token",
      "Bearer fresh-access-token",
      "Bearer fresh-access-token",
    ]);
    expect(results.map((r) => r.ok)).toEqual([true, true, true]);
  });

  it("triggers onAuthFailure and rejects with ApiError when refresh fails", async () => {
    const onAuthFailure = vi.fn();

    axios.defaults.adapter = async (config) => {
      if (config.url?.includes("/auth/refresh/")) {
        throw makeAxiosError(config, 401, {
          code: "token_not_valid",
          detail: "Refresh token invalid",
        });
      }
      throw makeAxiosError(config, 401, { detail: "Unauthorized" });
    };

    const client = new ApiClient({
      baseURL: "/api",
      getAccessToken: () => "expired-token",
      getRefreshToken: () => "invalid-refresh-token",
      onAuthFailure,
    });

    await expect(client.get("/protected/")).rejects.toBeInstanceOf(ApiError);
    expect(onAuthFailure).toHaveBeenCalledTimes(1);
  });

  it("sends FormData with multipart/form-data header and upload progress via postMultipart", async () => {
    let capturedContentType = null;
    let capturedData = null;
    let capturedOnUploadProgress = null;

    axios.defaults.adapter = async (config) => {
      capturedContentType = getHeader(config.headers, "Content-Type");
      capturedData = config.data;
      capturedOnUploadProgress = config.onUploadProgress;
      return {
        data: { uploaded: true },
        status: 201,
        statusText: "Created",
        headers: {},
        config,
      };
    };

    const client = new ApiClient({ baseURL: "/api" });
    const formData = new FormData();
    formData.append("file", new Blob(["hello"], { type: "text/plain" }), "hello.txt");
    const onProgress = vi.fn();

    const response = await client.postMultipart("/upload/", formData, onProgress);

    expect(response).toEqual({ uploaded: true });
    expect(capturedData).toBe(formData);
    expect(String(capturedContentType)).toContain("multipart/form-data");
    expect(capturedOnUploadProgress).toBe(onProgress);
  });
});
