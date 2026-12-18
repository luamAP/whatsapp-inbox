import { ApiClient } from "./ApiClient";
import { TokenStorage } from "./TokenStorage";

export const tokenStorage = new TokenStorage();

let authFailureHandler = () => {};
let tokensUpdatedHandler = (tokens) => {
  tokenStorage.updateTokens(tokens);
};

export function configureHttpClient({ onAuthFailure, onTokensUpdated } = {}) {
  if (typeof onAuthFailure === "function") {
    authFailureHandler = onAuthFailure;
  }
  if (typeof onTokensUpdated === "function") {
    tokensUpdatedHandler = onTokensUpdated;
  }
}

export const httpClient = new ApiClient({
  getAccessToken: () => tokenStorage.getAccessToken(),
  getRefreshToken: () => tokenStorage.getRefreshToken(),
  onTokensUpdated: (tokens) => tokensUpdatedHandler(tokens),
  onAuthFailure: (apiError) => authFailureHandler(apiError),
});

export default httpClient;
