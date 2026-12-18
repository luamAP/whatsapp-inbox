export const ACCESS_TOKEN_KEY = "whatsapp_inbox_access_token";
export const REFRESH_TOKEN_KEY = "whatsapp_inbox_refresh_token";
export const STORAGE_MODE_KEY = "whatsapp_inbox_storage_mode";

function resolveStorage(customStorage, globalKey) {
  if (customStorage !== undefined) {
    return customStorage;
  }
  if (typeof globalThis !== "undefined" && globalThis[globalKey]) {
    return globalThis[globalKey];
  }
  return null;
}

export class TokenStorage {
  constructor({ localStorageImpl, sessionStorageImpl } = {}) {
    this.localStorage = resolveStorage(localStorageImpl, "localStorage");
    this.sessionStorage = resolveStorage(sessionStorageImpl, "sessionStorage");
  }

  _clearStorageKeys(storage) {
    if (!storage) return;
    storage.removeItem(ACCESS_TOKEN_KEY);
    storage.removeItem(REFRESH_TOKEN_KEY);
    storage.removeItem(STORAGE_MODE_KEY);
  }

  _getStorageByMode(mode) {
    return mode === "session" ? this.sessionStorage : this.localStorage;
  }

  _getOppositeStorage(mode) {
    return mode === "session" ? this.localStorage : this.sessionStorage;
  }

  getMode() {
    if (this.sessionStorage?.getItem(STORAGE_MODE_KEY) === "session") {
      return "session";
    }
    if (this.localStorage?.getItem(STORAGE_MODE_KEY) === "local") {
      return "local";
    }
    if (
      this.sessionStorage?.getItem(ACCESS_TOKEN_KEY) ||
      this.sessionStorage?.getItem(REFRESH_TOKEN_KEY)
    ) {
      return "session";
    }
    return "local";
  }

  setTokens({ access = null, refresh = null } = {}, { expireOnTabClose = false } = {}) {
    const mode = expireOnTabClose ? "session" : "local";
    const targetStorage = this._getStorageByMode(mode);
    const oppositeStorage = this._getOppositeStorage(mode);

    this._clearStorageKeys(oppositeStorage);

    if (!targetStorage) return;

    targetStorage.setItem(STORAGE_MODE_KEY, mode);
    if (access) {
      targetStorage.setItem(ACCESS_TOKEN_KEY, access);
    } else {
      targetStorage.removeItem(ACCESS_TOKEN_KEY);
    }

    if (refresh) {
      targetStorage.setItem(REFRESH_TOKEN_KEY, refresh);
    } else {
      targetStorage.removeItem(REFRESH_TOKEN_KEY);
    }
  }

  updateTokens({ access, refresh } = {}) {
    const mode = this.getMode();
    const targetStorage = this._getStorageByMode(mode);
    const oppositeStorage = this._getOppositeStorage(mode);

    this._clearStorageKeys(oppositeStorage);

    if (!targetStorage) return;

    targetStorage.setItem(STORAGE_MODE_KEY, mode);
    if (access !== undefined) {
      if (access) {
        targetStorage.setItem(ACCESS_TOKEN_KEY, access);
      } else {
        targetStorage.removeItem(ACCESS_TOKEN_KEY);
      }
    }

    if (refresh !== undefined) {
      if (refresh) {
        targetStorage.setItem(REFRESH_TOKEN_KEY, refresh);
      } else {
        targetStorage.removeItem(REFRESH_TOKEN_KEY);
      }
    }
  }

  getAccessToken() {
    const storage = this._getStorageByMode(this.getMode());
    return storage?.getItem(ACCESS_TOKEN_KEY) ?? null;
  }

  getRefreshToken() {
    const storage = this._getStorageByMode(this.getMode());
    return storage?.getItem(REFRESH_TOKEN_KEY) ?? null;
  }

  clear() {
    this._clearStorageKeys(this.localStorage);
    this._clearStorageKeys(this.sessionStorage);
  }
}

export default TokenStorage;
