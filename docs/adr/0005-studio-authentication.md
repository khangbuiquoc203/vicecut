# ADR 0005: Password protection for Studio

- Status: accepted
- Context: Studio binds to `127.0.0.1` by default. Docker and "open it to my LAN" setups need a way to
  keep strangers out. The design requires a password before listening
  beyond localhost, scrypt hashing, an `HttpOnly; SameSite=Strict` cookie, CSRF protection and a sign-in
  rate limit.

## Decision

- **One shared password, no user accounts.** Studio is a single-operator tool.
- **Where it lives.** `data/auth.json` holds `{salt, digest}` (scrypt n=2^14, r=8, p=1, owner-only file).
  `VICECUT_PASSWORD` in the environment wins when set (Docker); the UI then cannot change it. The
  password itself is never stored or logged. Setting it: `vicecut set-password` or Settings > System.
- **Off by default on localhost.** With no password the API is open, as before. Once a password exists
  it is enforced everywhere, including on localhost.
- **`check_bind` refuses a non-loopback host without a password.** `serve` builds Studio first (to
  know whether a password exists), then checks, and shuts down cleanly when it refuses.
- **Sessions are in memory.** A random 256-bit id in the `vc_session` cookie (`HttpOnly`,
  `SameSite=Strict`, `Secure` over HTTPS), 12 h idle timeout. A restart signs everyone out.
- **CSRF: a synchroniser token bound to the session.** Sign-in also sets `vc_csrf` (readable by the
  SPA); every request that is not GET/HEAD/OPTIONS must send it as `X-CSRF-Token` and it must equal the
  token stored with that session. This is stricter than a plain double-submit cookie (an attacker who
  can plant a cookie still cannot forge a token the server never issued).
- **Rate limit.** 5 failed sign-ins per client address per minute, then 429 with `Retry-After`;
  a success clears the count. Keyed by the socket address (we do not trust `X-Forwarded-For`).
- **Changing the password ends every session**, including the caller's.
- **Public paths:** `/api/v1/healthz`, `/auth/login`, `/auth/session`, and the static SPA files (they
  hold no data). Everything else under `/api/v1`, including the SSE stream and clip media, needs the cookie.
- **Layering.** `domain/passwords.py` (hash, policy; the salt is passed in), `application/use_cases/auth.py`
  (sessions, limiter, CSRF, no I/O besides ports), `adapters/auth/` (file/env/memory stores, OS randomness),
  `adapters/web/security.py` (middleware and cookies).

## Consequences

- Behind a reverse proxy that terminates TLS, the `Secure` flag depends on the scheme Studio sees. Run
  uvicorn with `--proxy-headers` semantics or terminate TLS in front and bind Studio to localhost.
- All requests from one NAT share a rate-limit bucket; acceptable for a self-hosted tool.
- Not covered: multiple users, roles, SSO, password reset by e-mail. `vicecut set-password` is the
  recovery path for someone with shell access.
