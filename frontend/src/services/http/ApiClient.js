import axios from "axios";
import { env } from "../../config/env";

export class ApiError extends Error {
  constructor({ status = 0, code = "HTTP_ERROR", message = "Request failed", details = null } = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export const DEFAULT_AUTH_EXCLUDED_ENDPOINTS = [
  "/v1/auth/login/",
  "/v1/auth/refresh/",
  "/v1/auth/password-reset/",
  "/v1/auth/password-reset/verify/",
  "/v1/auth/password-reset/confirm/",
];

export class ApiClient {
  constructor({
    baseURL = env.apiBaseUrl,
    getAccessToken = () => null,
    getRefreshToken = () => null,
    onTokensUpdated = () => {},
    onAuthFailure = () => {},
    refreshEndpoint = "/v1/auth/refresh/",
    authExcludedEndpoints = DEFAULT_AUTH_EXCLUDED_ENDPOINTS,
  } = {}) {
    this.getAccessToken = getAccessToken;
    this.getRefreshToken = getRefreshToken;
    this.onTokensUpdated = onTokensUpdated;
    this.onAuthFailure = onAuthFailure;
    this.refreshEndpoint = refreshEndpoint;
    this.authExcludedEndpoints = authExcludedEndpoints;
    this._refreshPromise = null;

    this.client = axios.create({
      baseURL,
      headers: {
        "Content-Type": "application/json",
      },
    });

    this._setupInterceptors();
  }

  _setupInterceptors() {
    this.client.interceptors.request.use((config) => {
      const token = this.getAccessToken?.();
      if (token) {
        config.headers = config.headers || {};
        config.headers.Authorization = `Bearer ${token}`;
      }
      return config;
    });

    this.client.interceptors.response.use(
      (response) => response,
      async (error) => {
        const originalRequest = error?.config;
        const status = error?.response?.status ?? 0;
        const requestUrl = originalRequest?.url || "";
        const apiError = this._toApiError(error);

        if (status === 401 && apiError.code === "session_inactivity_expired") {
          this.onAuthFailure?.(apiError);
          return Promise.reject(apiError);
        }

        const isExcludedEndpoint =
          requestUrl.includes(this.refreshEndpoint) ||
          this.authExcludedEndpoints.some((endpoint) => requestUrl.includes(endpoint));

        if (status === 401 && originalRequest && !originalRequest._retry && !isExcludedEndpoint) {
          originalRequest._retry = true;

          try {
            if (!this._refreshPromise) {
              this._refreshPromise = this._performRefresh().finally(() => {
                this._refreshPromise = null;
              });
            }

            const newAccessToken = await this._refreshPromise;
            if (newAccessToken) {
              originalRequest.headers = originalRequest.headers || {};
              originalRequest.headers.Authorization = `Bearer ${newAccessToken}`;
            }

            return this.client(originalRequest);
          } catch (refreshError) {
            const refreshApiError = this._toApiError(refreshError);
            this.onAuthFailure?.(refreshApiError);
            return Promise.reject(refreshApiError);
          }
        }

        return Promise.reject(apiError);
      }
    );
  }

  async _performRefresh() {
    const refreshToken = this.getRefreshToken?.();
    if (!refreshToken) {
      throw new ApiError({
        status: 401,
        code: "NO_REFRESH_TOKEN",
        message: "Refresh token unavailable",
      });
    }

    const response = await this.client.post(this.refreshEndpoint, {
      refresh: refreshToken,
    });
    const tokens = response?.data || {};
    this.onTokensUpdated?.(tokens);
    return tokens.access || tokens.access_token || null;
  }

  _toApiError(error) {
    if (error instanceof ApiError) {
      return error;
    }

    const status = error?.response?.status ?? 0;
    const data = error?.response?.data;
    const code =
      (data && typeof data === "object" && (data.code || data.error_code)) ||
      error?.code ||
      "HTTP_ERROR";
    const message =
      (data && typeof data === "object" && (data.detail || data.message)) ||
      error?.message ||
      "Unexpected network error";
    const details = data && typeof data === "object" ? data : null;

    return new ApiError({ status, code, message, details });
  }

  async get(path, params = {}, config = {}) {
    const response = await this.client.get(path, { ...config, params });
    return response.data;
  }

  async post(path, data = {}, config = {}) {
    const response = await this.client.post(path, data, config);
    return response.data;
  }

  async put(path, data = {}, config = {}) {
    const response = await this.client.put(path, data, config);
    return response.data;
  }

  async patch(path, data = {}, config = {}) {
    const response = await this.client.patch(path, data, config);
    return response.data;
  }

  async delete(path, config = {}) {
    const response = await this.client.delete(path, config);
    return response.data;
  }

  async postMultipart(path, formData, onUploadProgress = null, config = {}) {
    const response = await this.client.post(path, formData, {
      ...config,
      headers: {
        ...(config.headers || {}),
        "Content-Type": "multipart/form-data",
      },
      ...(onUploadProgress ? { onUploadProgress } : {}),
    });
    return response.data;
  }
}

export default ApiClient;
