# Security policy

## Reporting a vulnerability

Please do not open a public issue for security problems. Use GitHub's private vulnerability reporting
("Security" tab > "Report a vulnerability") on this repository. If private advisories are not enabled
yet, email khangbuiquoc203@gmail.com and wait for a reply before disclosing the details. Include what
you found, how to reproduce it, and which version or commit you tested. We aim to acknowledge a report
within 7 days.

## What ViceCut protects, and how

- **Local by default.** Studio listens on `127.0.0.1`. It refuses to listen on any other address
  until a password is set (`vicecut set-password` or `VICECUT_PASSWORD`).
- **Password and sessions.** scrypt-hashed password, `HttpOnly; SameSite=Strict` session cookie,
  per-session CSRF token on every state-changing request, 5 failed sign-ins per minute per client.
  Details: [ADR 0005](docs/adr/0005-studio-authentication.md).
- **Secrets are write-only.** API keys and tokens entered in the web UI go to an encrypted vault
  (`data/secret.key` + `data/secrets.json`, owner-only). The API never returns a secret value; logs
  show only the scheme and host of outgoing requests.
- **Outgoing HTTP is allow-listed**, and subprocesses always get an argument list and a timeout.
- **Untrusted text.** Chat, transcripts and titles are treated as data: they are fenced and never
  followed as instructions by the language-model prompts.
- **Safe defaults.** `publish.mode = "dry_run"`; clips from auto-discovered channels are held for review.
- **No telemetry.** ViceCut sends nothing to its authors.

## Out of scope

- Anyone with shell access to the machine can read `data/` (the vault key sits next to the vault).
- Studio does not terminate TLS. Put it behind a reverse proxy if you expose it beyond a trusted network.
- Automating TikTok in a browser may breach TikTok's terms; ViceCut does not evade captchas or fake
  browser fingerprints, and will not accept contributions that do.
