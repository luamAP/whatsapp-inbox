import { httpClient } from "./httpClient";

export class AuthService {
  constructor(client = httpClient) {
    this.client = client;
  }

  login({ email, password }) {
    return this.client.post("/v1/auth/login/", { email, password });
  }

  refresh(refresh) {
    return this.client.post("/v1/auth/refresh/", { refresh });
  }

  logout(refresh = null) {
    return this.client.post("/v1/auth/logout/", refresh ? { refresh } : {});
  }

  requestPasswordReset(email) {
    return this.client.post("/v1/auth/password-reset/", { email });
  }

  verifyPasswordResetCode({ email, code }) {
    return this.client.post("/v1/auth/password-reset/verify/", { email, code });
  }

  confirmPasswordReset({ email, code, new_password }) {
    return this.client.post("/v1/auth/password-reset/confirm/", {
      email,
      code,
      new_password,
    });
  }

  getProfile() {
    return this.client.get("/v1/profile/");
  }

  updateProfile(payload) {
    return this.client.patch("/v1/profile/", payload);
  }

  updateAvailability(availability) {
    return this.client.patch("/v1/profile/availability/", { availability });
  }

  changePassword({ current_password, new_password }) {
    return this.client.post("/v1/profile/change-password/", {
      current_password,
      new_password,
    });
  }

  getSecuritySettings() {
    return this.client.get("/v1/auth/settings/");
  }

  updateSecuritySettings(payload) {
    return this.client.patch("/v1/auth/settings/", payload);
  }

  static login(payload) {
    return authService.login(payload);
  }

  static refresh(refresh) {
    return authService.refresh(refresh);
  }

  static logout(refresh = null) {
    return authService.logout(refresh);
  }

  static requestPasswordReset(email) {
    return authService.requestPasswordReset(email);
  }

  static verifyPasswordResetCode(payload) {
    return authService.verifyPasswordResetCode(payload);
  }

  static confirmPasswordReset(payload) {
    return authService.confirmPasswordReset(payload);
  }

  static getProfile() {
    return authService.getProfile();
  }

  static updateProfile(payload) {
    return authService.updateProfile(payload);
  }

  static updateAvailability(availability) {
    return authService.updateAvailability(availability);
  }

  static changePassword(payload) {
    return authService.changePassword(payload);
  }

  static getSecuritySettings() {
    return authService.getSecuritySettings();
  }

  static updateSecuritySettings(payload) {
    return authService.updateSecuritySettings(payload);
  }
}

export const authService = new AuthService();

export default authService;
