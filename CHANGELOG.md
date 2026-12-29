# Changelog

All notable changes to **ADA Turbo** are documented in this file.

## [2.2.0] — 2026-12-29

### Added
- **Chained Multi-Agent Pipeline Streaming (`POST /api/pipeline-stream`)**: Running **Live AI** on a pipeline in the Playground now executes every role sequentially, feeds prior outputs into the next step, animates each agent live in Pixel Office, saves individual step deliverables + the combined report to Kanban, and streams total token/cost usage.
- **CLI diagnostics & ergonomics**: Added `ada-turbo --version` / `-V`, `ada-turbo doctor` (`--doctor`) environment readiness check, and `--open` to launch the Pixel Office UI in the default browser on the resolved port.
- **Real MCP `stdio` JSON-RPC E2E test**: Spawns `python -m ada_turbo.cli --no-web` in a subprocess and verifies `initialize` → `tools/list` → `tools/call` → `resources/read` framing with zero stdout pollution.

### Security
- **SSRF redirect-hop protection**: Added `_SafeRedirectHandler` & `safe_urlopen()` in `ada_turbo/tools_engine.py` and applied them to both SEO URL auditing and webhook exports so HTTP `301/302` redirects to private/loopback/metadata IPs are blocked.
- **`.gitignore` hardening**: Added `.ada-turbo/` so local outputs, brand profiles, and custom agents are never accidentally committed.

### Changed
- Updated `smithery.yaml` to launch `uvx ada-turbo-ai-mcp --no-web`.
- Upgraded GitHub Actions workflows (`checkout@v7`, `setup-python@v7`, `configure-pages@v6`, `upload-pages-artifact@v5`, `deploy-pages@v5`) to remove Node 20 deprecation warnings.

## [2.1.0] — 2026-12-29

### Added
- **Embedded MCP App redesign (`ui://ada-turbo/pixel-office.html`)**: Dark-studio layout matching the main workstation UI (`#0c0e13`, `#12151d`, `#f59e0b`), dynamic `__version__`, KPI strip (roles, custom agents, deliverables breakdown, pipelines, events), and zero external CDNs.
- **Custom Agents Manager UI & REST CRUD**: `GET/POST/DELETE /api/custom-agents` and a new **Custom Agents** tab inside the Brand modal to create, edit, and delete `.ada-turbo/agents/*.md` roles directly from the browser (automatically surfaced in the Playground selector).
- **LLM Connection Test (`POST /api/llm-test`)**: Verify Gemini, OpenAI, Anthropic, Ollama, Custom URL, or Builtin connectivity with latency reporting right inside the Model Settings modal (zero API key leakage).
- **Deliverables Delete & Search**: Added `DELETE /api/deliverables/<id>`, CORS `DELETE` support, a live Kanban filter input, and per-card Delete buttons.
- **Playground Preview / Raw Toggle**: Rendered Markdown preview by default with a one-click Raw source toggle and clean raw-source copy.
- **Terminal Copy button**: One-click Copy Markdown action alongside Webhook and `.md` Download.
- **Setup Wizard Windsurf & VS Code tabs**: Added `.vscode/mcp.json` (`servers`) and Windsurf configs to `/api/config` and the Setup modal.
- **Localized CFO Calculator & Demo Mode Fallback**: All CFO form labels and mode names translate cleanly between TR and EN, and GitHub Pages Demo Mode now computes CFO metrics client-side.
- **Global `Ctrl+K` / `Cmd+K` shortcut**: Opens the left sidebar (if collapsed) and focuses the agent search input.
- **Dynamic version badge**: `/api/status` now returns `version` so the header pill stays automatically synced with `__version__`.

### Fixed
- **Intent routing for Customer Success**: Queries like `"müşteri churn analizi ve nps raporu yaz"` now route cleanly to `/cs` instead of `/growth`.
- **Remaining `Press Start 2P` references**: Replaced the last two legacy pixel-font rules in `static/css/main.css` with `var(--font-mono)`.
- **Narrow viewport collapsed panel border**: Cleared the 1px sidebar border when collapsed under `1100px` width.

## [2.0.1] — 2026-12-28

### Fixed
- **Playground agent inference**: `/api/llm-generate` and `/api/llm-stream` now derive canonical `agentSlug` / `agent` from `komut` when omitted, preventing generic `# Ajan Raporu` outputs.
- **Native English templates for all 26 roles**: Replaced substring translation with `_generate_raw_output_en()` (zero Turkish leaks, no `"Goodleştirme"` corruption); enforced by `ada_turbo/evals.py`.
- **Favicon & 403 console error**: Added inline SVG favicon in `index.html` and returned `204 No Content` for `/favicon.ico`.
- **Playground language refresh**: Reloads command/pipeline dropdown options whenever language switches between `TR` and `EN`.
- **CI evals & regression tests**: Added explicit `python -m ada_turbo.evals` step in `ci.yml` plus regression tests for agent inference and `/favicon.ico`.

### Added
- **Deterministic Tools Modal (`🔧 Araçlar / Tools`)**: Interactive web UI for CFO Calculator (`runway`, `mrr`, `unit_economics`, `pnl`), SSRF-protected SEO URL Audit, and Brand Domain DNS Check.
- **Terminal Webhook button**: Export active Terminal deliverables directly to Slack/Discord/HTTPS webhooks.

## [2.0.0] — 2026-12-28

### Added
- **Clean `ada_turbo/` Python package** with wheel hygiene (no GIFs, no legacy top-level `src/` or `server.py` leak into `site-packages`).
- **Dual MCP SDK v1 & v2 compatibility** (`MCPServer` on `mcp>=2.0`, `FastMCP` fallback on `mcp 1.x`).
- **MCP App (`ui://ada-turbo/pixel-office.html`)** via `ada_ofis` tool with Antigravity side-pane/global entrypoints.
- **12 dedicated slash prompts** in addition to `ada`.
- **Multi-agent pipelines** (`ada_pipeline`, `/api/pipelines`, `/api/pipeline`): `lansman`/`launch`, `kriz`/`crisis`, `buyume`/`growth`, `yeni-urun`/`new-product`, `icerik-makinesi`/`content-engine`.
- **Token-efficient section slicing**: `get_workflow()` slices only the requested agent's H2 section (~65–80% smaller prompts).
- **English command aliases** (`/strategy`, `/brand`, `/creative`, `/seo`, `/crisis`, `/manager`, etc.) and **free-text natural-language intent routing**.
- **Persistent Brand Profile** (`.ada-turbo/brand.md`, `ada_marka_profili`, UI editor modal) auto-injected into workflows.
- **Custom User Agents** loaded from `.ada-turbo/agents/*.md`.
- **Deterministic Zero-Hallucination Tools**: `ada_cfo_hesapla` (exact MRR/NRR/GRR/LTV:CAC/Runway/P&L), `ada_seo_denetle` (SSRF-protected live URL SEO audit), and `ada_marka_domain_kontrol` (preliminary DNS domain & handle check).
- **Deliverables Store & Kanban Approval Board** (`draft` → `qc` → `approved`), `.md` download, and Slack/Discord/HTTPS webhook export.
- **Real token-by-token LLM streaming** (`POST /api/llm-stream`), **Ollama / OpenAI-compatible custom provider**, `.env` auto-loading, and live token/cost usage tracking.
- **Sprite Atlas** (`static/sprite_atlas.png`, 38.7 KB — 1 request instead of 52) and **modular frontend** (`static/css/main.css`, `static/js/*`).
- **UX upgrades**: Day/Night theme, optional 8-bit Web Audio chiptune sounds, thought/completion bubbles, collapsible side panels, history hydration on load, `uvx`/Local Setup toggle, bilingual search, and standalone GitHub Pages Demo Mode.
- **CLI enhancements**: `--no-web`, `--host`, `--transport {stdio,streamable-http,sse}`, `--mcp-port`.
- **Security hardening**: `127.0.0.1` default bind, localhost-only CORS, strict static asset allowlist, path traversal whitelist on `load_reference`, SSRF IP blocking, Gemini `x-goog-api-key` header, and XSS-safe Markdown escaping in the frontend.
- **Prompt Eval Suite** (`ada_turbo/evals.py`), **CI & Pages workflows**, **Dockerfile**, and **community templates**.
- **Commercial License** guidance directing commercial/agency/enterprise users to **https://getadaai.com**.

### Changed
- Runtime state moved to `~/.ada-turbo/agent_status.json` (`ADA_TURBO_STATE_DIR` override) with `threading.Lock` + atomic writes and cross-process SSE file watcher.
- Root PNG screenshots converted to optimized WebP under `docs/assets/` (87.6% size reduction).
- Synced `references/*.md` → `skill/kaynak/references/*.md`, fixed missing `/performans` entry in `SKILL.md` / `SKILL_en.md`, and rebuilt `skill/ada-turbo-skill.skill`.

## [1.0.0]
- Initial release with 26 agency roles, MCP stdio server, SSE Pixel Office Visualizer, and multi-provider LLM tester.
