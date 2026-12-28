# Security Policy

## Local Server Design (v2.0+)
- Pixel Office binds to `127.0.0.1` by default (never `0.0.0.0` unless explicitly requested via `--host`).
- CORS headers allow only `http(s)://localhost` and `http(s)://127.0.0.1` origins.
- Static serving uses an explicit allowlist (`index.html`, `static/`, `animasyonlar/anim/*_strip.png`, `docs/assets/`).
- Outbound URL tools (SEO auditor, webhook exporter) enforce strict SSRF protection blocking private, loopback, link-local, and reserved IP ranges.
- API keys are passed via HTTP headers (`x-goog-api-key`, `Authorization`, `x-api-key`), never in URL query strings, and may be supplied via server `.env` variables.
- Frontend Markdown and log rendering escape HTML entities before DOM insertion.

## Reporting a Vulnerability
Please report security issues privately to **hello@adacreative.co** instead of opening a public issue.
