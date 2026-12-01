import { afterEach, describe, expect, it, vi } from "vitest";

import { csrfToken, notifyIfUnauthorized, setUnauthorizedHandler, withCsrf } from "./auth";

afterEach(() => {
  setUnauthorizedHandler(null);
  document.cookie = "vc_csrf=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/";
});

describe("csrfToken", () => {
  it("finds the token among other cookies and decodes it", () => {
    expect(csrfToken("a=1; vc_csrf=tok%2Fen; b=2")).toBe("tok/en");
  });

  it("is empty when signed out", () => {
    expect(csrfToken("a=1; b=2")).toBe("");
    expect(csrfToken("")).toBe("");
  });
});

describe("withCsrf", () => {
  const post = () => new Request("http://localhost/api/v1/engine:start", { method: "POST" });

  it("adds the header to state-changing requests only", () => {
    document.cookie = "vc_csrf=abc; path=/";
    expect(withCsrf(post()).headers.get("X-CSRF-Token")).toBe("abc");
    expect(withCsrf(new Request("http://localhost/api/v1/clips")).headers.get("X-CSRF-Token")).toBeNull();
  });

  it("sends nothing without a token", () => {
    expect(withCsrf(post()).headers.get("X-CSRF-Token")).toBeNull();
  });
});

describe("notifyIfUnauthorized", () => {
  const request = (path: string) => new Request(`http://localhost${path}`);

  it("tells the app when the session ended", () => {
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    notifyIfUnauthorized(request("/api/v1/clips"), new Response(null, { status: 401 }));
    expect(handler).toHaveBeenCalledTimes(1);
  });

  it("ignores other statuses and a wrong password at sign-in", () => {
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    notifyIfUnauthorized(request("/api/v1/clips"), new Response(null, { status: 500 }));
    notifyIfUnauthorized(request("/api/v1/auth/login"), new Response(null, { status: 401 }));
    expect(handler).not.toHaveBeenCalled();
  });
});
