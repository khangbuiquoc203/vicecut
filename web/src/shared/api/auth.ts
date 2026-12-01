// Sign-in plumbing shared by the API client: the CSRF header and "you were signed out" signal.

const CSRF_COOKIE = "vc_csrf";
export const CSRF_HEADER = "X-CSRF-Token";
const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);

/** The CSRF token the server put in a script-readable cookie at sign-in ("" when signed out). */
export function csrfToken(cookies: string = typeof document === "undefined" ? "" : document.cookie): string {
  for (const part of cookies.split(";")) {
    const [name, ...value] = part.trim().split("=");
    if (name === CSRF_COOKIE) return decodeURIComponent(value.join("="));
  }
  return "";
}

/** Adds the CSRF header to a state-changing request (reads never need it). */
export function withCsrf(request: Request): Request {
  const token = csrfToken();
  if (token && !SAFE_METHODS.has(request.method.toUpperCase())) request.headers.set(CSRF_HEADER, token);
  return request;
}

let onUnauthorized: (() => void) | null = null;

export function setUnauthorizedHandler(handler: (() => void) | null): void {
  onUnauthorized = handler;
}

/** A 401 from anywhere but the sign-in call itself means the session ended. */
export function notifyIfUnauthorized(request: Request, response: Response): void {
  if (response.status === 401 && !new URL(request.url).pathname.endsWith("/auth/login")) onUnauthorized?.();
}
