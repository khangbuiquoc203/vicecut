# ADR 0016: Redirects are checked against the outbound allowlist

- Date: 2026-12-04
- Status: accepted (decision of the project owner)

## Context

Every outbound HTTP request goes through `UrllibHttpClient`, which refuses hosts outside an allowlist,
so data from outside (chat, transcripts, LLM output) can never make the app call an arbitrary host.
The client checked only the first URL: `urllib` follows 301, 302, 303, 307 and 308 redirects on its
own, to any host. A server on the allowlist, or anyone able to make it answer with a redirect, could
send the request elsewhere, with its body (307 and 308 keep it). A test with a local server
redirecting to a name outside the allowlist showed the redirect being followed.

## Decision

- The client builds its own `urllib` opener whose redirect handler checks the target of every redirect
  with the same rule as the first request, and raises `HostNotAllowedError` when it is outside.
- Redirects between allowed hosts are still followed.
- The Rust port does the same: its client follows redirects through a policy that applies the
  allowlist to every hop.

## Consequences

- A service that moves to a new host fails with a clear error until the host is added, instead of
  being reached silently.
- Tests in `python/tests/unit/test_http_redirects.py` cover `send` and `stream_lines`.
