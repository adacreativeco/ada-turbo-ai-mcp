# ADA Turbo — Agency OS & Pixel Office

[![MCP](https://img.shields.io/badge/MCP-Model_Context_Protocol-f59e0b?style=flat-square)](https://modelcontextprotocol.io/)
[![PyPI](https://img.shields.io/pypi/v/ada-turbo-ai-mcp?style=flat-square&color=3775A9)](https://pypi.org/project/ada-turbo-ai-mcp/)
[![Live Demo](https://img.shields.io/badge/Live_Demo-Pixel_Office-f59e0b?style=flat-square)](https://adacreativeco.github.io/ada-turbo-ai-mcp/)
[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square)](https://python.org)
[![License](https://img.shields.io/badge/License-PolyForm_NC-22c55e?style=flat-square)](LICENSE)
[![Commercial](https://img.shields.io/badge/Commercial-getadaai.com-f97316?style=flat-square)](https://getadaai.com)

**English** | [Türkçe](README.tr.md)

Turn your IDE into a structured 26-role creative agency. **ADA Turbo** exposes the **ADA Creative Co.** agency operating system over **MCP (Model Context Protocol)** — complete with token-sliced workflows, deterministic financial/SEO/domain tools, multi-agent pipelines, an embedded MCP App view, and a local **Pixel Office** workstation UI.

> **Commercial Use:** This repository is licensed under **PolyForm Noncommercial 1.0.0**. For commercial, client, agency, startup, or enterprise use, visit **[getadaai.com](https://getadaai.com)**.

---

## Preview

**Live Demo (no install required):** [adacreativeco.github.io/ada-turbo-ai-mcp](https://adacreativeco.github.io/ada-turbo-ai-mcp/)

![ADA Turbo Pixel Office](animasyonlar/ada-turbo-walk-preview.gif)

| Pixel Office Workstation | Workflow & Live AI Playground |
| :---: | :---: |
| ![Pixel Office Dashboard](docs/assets/dashboard_screenshot_en.webp) | ![Playground](docs/assets/playground_screenshot_en.webp) |

---

## Quick Start

### With `uvx` (recommended)
```bash
uvx ada-turbo-ai-mcp
```

Common flags:
```bash
uvx ada-turbo-ai-mcp --web --open                               # Web visualizer only + open browser
uvx ada-turbo-ai-mcp --no-web                                   # Headless MCP stdio only
uvx ada-turbo-ai-mcp doctor                                     # Check Python, MCP SDK, keys & port
uvx ada-turbo-ai-mcp --version                                  # Print installed version
uvx ada-turbo-ai-mcp --transport streamable-http --mcp-port 8001 # Remote MCP HTTP
```

### From source / Docker
```bash
git clone https://github.com/adacreativeco/ada-turbo-ai-mcp.git
cd ada-turbo-ai-mcp
pip install -e .
python server.py
```
```bash
docker build -t ada-turbo .
docker run -p 8001:8001 -v ada_data:/data ada-turbo
```
Open `http://127.0.0.1:8000` (auto-selects a free port if `8000` is busy).

---

## IDE Setup (MCP)

Add to Antigravity (`mcp_config.json`), Cursor (`~/.cursor/mcp.json` or `.cursor/mcp.json`), Windsurf, VS Code (`.vscode/mcp.json`), or Claude Desktop (`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "ada-turbo": {
      "command": "uvx",
      "args": ["ada-turbo-ai-mcp"]
    }
  }
}
```

Claude Code CLI:
```bash
claude mcp add ada-turbo -- uvx ada-turbo-ai-mcp
```

---

## Key Capabilities (v2.2.0)

| Area | What's included |
| --- | --- |
| **MCP Server (v1 & v2)** | Dual compatibility with `mcp>=2.0` (`MCPServer`) and `mcp 1.x` (`FastMCP`), 11 annotated tools, 5+ resources, 13 slash prompts, and `ui://ada-turbo/pixel-office.html` MCP App (`ada_ofis`) |
| **Token-Efficient Slicing** | Calling `/copy tagline` sends only the Copywriter section instead of the entire department doc (`-89.4%` on `/seo-altyapisi`, `-87.6%` on `/cfo`, `-76.9%` on `/copy`) |
| **Routing & Aliases** | Canonical Turkish commands, English aliases (`/strategy`, `/brand`, `/creative`, `/seo`, `/crisis`, `/manager`), and free-text intent routing |
| **Multi-Agent Pipelines** | `ada_pipeline` & real chained `POST /api/pipeline-stream` sequentially execute roles (`launch`, `crisis`, `growth`, `new-product`, `content-engine`), passing prior outputs to the next agent and saving step + combined deliverables |
| **Brand Profile & Custom Agents** | `.ada-turbo/brand.md` auto-injection and browser CRUD manager for custom roles under `.ada-turbo/agents/*.md` |
| **Deterministic Tools** | `ada_cfo_hesapla` (exact MRR, NRR, GRR, LTV:CAC, P&L, 4-scenario Runway — works in Demo Mode too!), `ada_seo_denetle` (SSRF-protected live URL audit), `ada_marka_domain_kontrol` (preliminary DNS check) — available over both MCP and the Web UI **Tools** modal |
| **Live LLM Streaming** | Real token-by-token SSE streaming (`/api/llm-stream`) + live **Test Connection** (`/api/llm-test`) for Gemini, OpenAI, Anthropic Claude, Ollama, and custom OpenAI-compatible endpoints, with `.env` key auto-loading and token/cost tracking |
| **Deliverables Kanban** | Save real outputs, search/filter cards, move across `Draft` → `QC Review` → `Approved`, delete, copy, download `.md`, or export via Slack/Discord/HTTPS webhook |
| **Pixel Office UI** | Dark-studio workstation UI (`Space Grotesk` / `Inter` / `JetBrains Mono`), Playground Preview/Raw toggle, `Ctrl+K` quick search, single **38.7 KB** sprite atlas (52 strips → 1 request), Day/Night backdrop, optional 8-bit Web Audio cues, collapsible sidebars, TR/EN toggle, and standalone Demo Mode |
| **Security Hardening** | `127.0.0.1` default bind, localhost-only CORS, strict static asset allowlist, reference path-traversal whitelist, SSRF IP & redirect-hop blocking, `x-goog-api-key` header for Gemini, and XSS-safe Markdown escaping |

---

## All 26 Agency Roles

1. **Strategy & Brand (2):** Strategy Director (`/strateji`, `/strategy`), Brand Strategist (`/marka`, `/brand`).
2. **Creative Team (4):** Creative Director (`/yaratici`, `/creative`), Copywriter (`/copy`), Art Director (`/art`), Producer (`/yapim`, `/producer`).
3. **Marketing & Growth (8):** Performance Marketing (`/performans`, `/performance`), SEO Specialist (`/seo-altyapisi`, `/seo`), Email & CRM (`/email`), Growth Hacker (`/growth`), Social Media (`/sosyal`, `/social`), Content Strategist (`/icerik`, `/content`), Influencer Lead (`/influencer`), Media Planner (`/medya`, `/media`).
4. **Client & Operations (5):** Account Manager (`/hesap`, `/account`), Project Manager (`/proje`, `/project`), Customer Success (`/cs`), Crisis Comms (`/kriz`, `/crisis`), PR Specialist (`/pr`).
5. **Analytics, Product & Tech (7):** Analytics (`/analitik`, `/analytics`), CFO (`/cfo`), CEO / Product (`/ceo`), CTO (`/cto`), Chief of Staff (`/cos`), Intelligence (`/intel`), Manager / Orchestrator (`/mudur`, `/manager`).

---

## Repository Structure

```
ada-turbo-ai-mcp/
├── ada_turbo/          # Installable Python package (catalog, paths, workflow, tools, MCP, web, evals, CLI)
├── static/             # Studio CSS, modular JS, and 38.7 KB sprite atlas
├── references/         # Bilingual department knowledge bases (single source of truth)
├── scripts/            # build_sprite_atlas.py & sync_skill.py
├── docs/assets/        # Optimized WebP screenshots
├── tests/              # Unit, security, tools, catalog-sync & eval tests
└── server.py           # Backward-compatible launcher shim
```

---

## Development

```bash
pip install -e ".[dev]"
python -m unittest discover -s tests -v
python -m ada_turbo.evals
ruff check ada_turbo tests scripts server.py
python -m build
```

---

## License

- **Noncommercial / Personal / Educational / Research:** PolyForm Noncommercial License 1.0.0 — see [LICENSE](LICENSE).
- **Commercial / Agency / Startup / Enterprise Use:** **[getadaai.com](https://getadaai.com)**

Built by [ADA Creative Co.](https://github.com/adacreativeco)
