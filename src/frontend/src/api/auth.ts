/**
 * Per-launch API token handling.
 *
 * The backend generates a token at startup and main.py opens the window at
 * `http://host:port/?token=<token>`. We persist it in sessionStorage and strip it
 * from the address bar.
 *
 * Dev mode (`vite` on :5173 proxying to the backend): open
 * `http://localhost:5173/?token=...` using the token URL the backend prints to stdout.
 */
export const TOKEN_STORAGE_KEY = "prompter_token";
export const TOKEN_HEADER = "X-Prompter-Token";
export const AUTH_ERROR_MESSAGE = "session token invalid, restart Prompter";

let cachedToken: string | null = null;
const authListeners = new Set<() => void>();

export function initToken(): string {
  try {
    const params = new URLSearchParams(window.location.search);
    const fromUrl = params.get("token");
    if (fromUrl) {
      sessionStorage.setItem(TOKEN_STORAGE_KEY, fromUrl);
      cachedToken = fromUrl;
      params.delete("token");
      const query = params.toString();
      const clean = `${window.location.pathname}${query ? `?${query}` : ""}${window.location.hash}`;
      window.history.replaceState(null, "", clean);
      return fromUrl;
    }
    cachedToken = sessionStorage.getItem(TOKEN_STORAGE_KEY) ?? cachedToken ?? "";
  } catch {
    cachedToken = cachedToken ?? "";
  }
  return cachedToken ?? "";
}

export function getToken(): string {
  return cachedToken ?? initToken();
}

export function authHeaders(extra?: HeadersInit): Headers {
  const headers = new Headers(extra);
  headers.set(TOKEN_HEADER, getToken());
  return headers;
}

export function buildWsUrl(): string {
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${protocol}//${window.location.host}/ws?token=${encodeURIComponent(getToken())}`;
}

export function onAuthError(listener: () => void): () => void {
  authListeners.add(listener);
  return () => {
    authListeners.delete(listener);
  };
}

export function notifyAuthError(): void {
  authListeners.forEach((l) => l());
}

/** fetch wrapper that attaches the token header and reports HTTP 401. */
export async function authFetch(url: string, init: RequestInit = {}): Promise<Response> {
  const response = await fetch(url, { ...init, headers: authHeaders(init.headers) });
  if (response.status === 401) {
    notifyAuthError();
  }
  return response;
}
