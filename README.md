# ADA Turbo v2.0 — Agency OS & Pixel Office

<div align="center">

[![MCP](https://img.shields.io/badge/MCP-Model_Context_Protocol-6366f1?style=for-the-badge&logo=anthropic&logoColor=white)](https://modelcontextprotocol.io/)
[![PyPI](https://img.shields.io/pypi/v/ada-turbo-ai-mcp?style=for-the-badge&color=3775A9&logo=pypi&logoColor=white)](https://pypi.org/project/ada-turbo-ai-mcp/)
[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![License](https://img.shields.io/badge/License-PolyForm_NC-10b981?style=for-the-badge)](LICENSE)
[![Commercial](https://img.shields.io/badge/Commercial_Use-getadaai.com-f97316?style=for-the-badge)](https://getadaai.com)
[![Smithery](https://img.shields.io/badge/Smithery-Ready-f59e0b?style=for-the-badge)](https://smithery.ai)
[![Case Study](https://img.shields.io/badge/Case_Study-ADA_Creative_Co.-0ea5e9?style=for-the-badge&logo=safari&logoColor=white)](https://adacreative.co/vaka-analizleri/ada-turbo-mcp)

<br/>

**🇺🇸 English Documentation | 🇹🇷 [Türkçe Dokümantasyon](README.tr.md)**

<p align="center">
  <strong>Transform your IDE into a full-scale creative agency.</strong><br/>
  ADA Turbo delivers the <strong>ADA Creative Co.</strong> agency operating system with <strong>26 specialized AI roles</strong> via <strong>MCP (Model Context Protocol)</strong>, paired with a real-time retro CRT <strong>Pixel Office Visualizer</strong>.
</p>

</div>

> **Commercial / Agency / Startup Use:** This open-source repository is licensed under **PolyForm Noncommercial 1.0.0**. For commercial, client, agency, or enterprise usage, please use **[getadaai.com](https://getadaai.com)**.

---

## 🎬 Live Office & Animation Preview

<div align="center">
  <img src="animasyonlar/ada-turbo-walk-preview.gif" alt="Pixel Office Characters Walking Animation" width="100%" />
</div>

<br/>

| 🏢 Pixel Office Visualizer | 🧪 CRT Workflow Playground |
| :---: | :---: |
| ![Pixel Office Dashboard](docs/assets/dashboard_screenshot_en.webp) | ![CRT Workflow Playground](docs/assets/playground_screenshot_en.webp) |

---

## ⚡ Quick Start

### Option A: Zero-Install with `uvx` (Recommended)
```bash
uvx ada-turbo-ai-mcp
```
- Web visualizer only: `uvx ada-turbo-ai-mcp --web`
- Headless MCP only (no port opened): `uvx ada-turbo-ai-mcp --no-web`
- Remote MCP Streamable HTTP: `uvx ada-turbo-ai-mcp --transport streamable-http --mcp-port 8001`

### Option B: Local Python / Docker
```bash
git clone https://github.com/adacreativeco/ada-turbo-ai-mcp.git
cd ada-turbo-ai-mcp
pip install -e .
python server.py
```
Or with Docker:
```bash
docker build -t ada-turbo .
docker run -p 8001:8001 -v ada_data:/data ada-turbo
```
Open [http://127.0.0.1:8000](http://127.0.0.1:8000) (auto-fallback if busy).

---

## 🚀 What's New in v2.0

- **Hardened Local Security:** Binds to `127.0.0.1` by default, localhost-only CORS, strict static asset allowlist, reference path-traversal whitelist, SSRF IP blocking, `x-goog-api-key` header for Gemini, and XSS-safe Markdown escaping.
- **MCP SDK v1 & v2 Ready + MCP Apps:** Runs seamlessly on both `mcp>=2.0` (`MCPServer`) and `mcp 1.x` (`FastMCP`). Ships an embedded `ui://ada-turbo/pixel-office.html` MCP App (`ada_ofis`), 11 annotated tools, 5+ resources, and 13 slash prompts.
- **Token-Efficient Section Slicing:** Calling `/copy tagline` sends only the Copywriter section (~65–80% fewer prompt tokens than the full department doc).
- **English Command Aliases & Free-Text Intent Routing:** Use `/strategy`, `/brand`, `/creative`, `/seo`, `/crisis`, `/manager`, or natural-language tasks directly in `ada_workflow`.
- **Multi-Agent Pipelines (`ada_pipeline`):** Built-in chains for `launch`, `crisis`, `growth`, `new-product`, and `content-engine`.
- **Persistent Brand Profile & Custom Agents:** Auto-inject `.ada-turbo/brand.md` into every workflow and drop custom roles into `.ada-turbo/agents/*.md`.
- **Deterministic Zero-Hallucination Tools:**
  - `ada_cfo_hesapla`: Exact MRR, NRR, GRR, LTV:CAC, Payback, P&L, and 4-scenario Runway math.
  - `ada_seo_denetle`: SSRF-protected live URL SEO audit (`title`, meta, canonical, H1, OG, `alt`, `robots.txt`, `sitemap.xml`).
  - `ada_marka_domain_kontrol`: Preliminary DNS & social handle availability check.
- **Real Token-by-Token LLM Streaming + Ollama / Custom Provider:** Stream live from Gemini, OpenAI, Anthropic Claude, Ollama, or any OpenAI-compatible endpoint via `/api/llm-stream` with token/cost estimates and `.env` key auto-detection.
- **Deliverables Kanban & Webhook Export:** Save real outputs (`draft` → `qc` → `approved`), download `.md`, or push to Slack / Discord / HTTPS webhooks.
- **Fast Modular Frontend + Sprite Atlas:** 52 sprite strips packed into a single **38.7 KB** atlas (`static/sprite_atlas.png`), Day/Night theme, optional 8-bit Web Audio chiptune sounds, collapsible panels, history hydration, and standalone GitHub Pages Demo Mode.

---

## 🔌 IDE Integration (MCP)

Add to Antigravity (`mcp_config.json`), Cursor (`~/.cursor/mcp.json` or `.cursor/mcp.json`), or Claude Desktop (`claude_desktop_config.json`):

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

## 👥 All 26 Agency Roles (5 Departments)

1. **Strategy & Brand (2):** Strategy Director (`/strateji`, `/strategy`), Brand Strategist (`/marka`, `/brand`).
2. **Creative Team (4):** Creative Director (`/yaratici`, `/creative`), Copywriter (`/copy`), Art Director (`/art`), Producer (`/yapim`, `/producer`).
3. **Marketing & Growth (8):** Performance Marketing (`/performans`, `/performance`), SEO Specialist (`/seo-altyapisi`, `/seo`), Email & CRM (`/email`), Growth Hacker (`/growth`), Social Media (`/sosyal`, `/social`), Content Strategist (`/icerik`, `/content`), Influencer Lead (`/influencer`), Media Planner (`/medya`, `/media`).
4. **Client & Operations (5):** Account Manager (`/hesap`, `/account`), Project Manager (`/proje`, `/project`), Customer Success (`/cs`), Crisis Comms (`/kriz`, `/crisis`), PR Specialist (`/pr`).
5. **Analytics, Product & Tech (7):** Analytics (`/analitik`, `/analytics`), CFO (`/cfo`), CEO / Product (`/ceo`), CTO (`/cto`), Chief of Staff (`/cos`), Intelligence (`/intel`), Manager / Orchestrator (`/mudur`, `/manager`).

---

## 📂 Architecture

```
ada-turbo-ai-mcp/
├── ada_turbo/                  ← Installable Python package
│   ├── catalog.py              ← Single source of truth (26 roles, aliases, intents, pipelines)
│   ├── paths.py                ← State dir (~/.ada-turbo), .env loader, UTF-8 stdio guard
│   ├── workflow_manager.py     ← Slicing, brand profile, custom agents, deliverables, atomic state
│   ├── tools_engine.py         ← Deterministic CFO math, SEO auditor, DNS checker
│   ├── mcp_server.py           ← Dual v1/v2 MCP server + MCP App + 13 prompts
│   ├── web_server.py           ← Hardened HTTP/SSE server, LLM streaming, webhooks
│   ├── evals.py                ← Prompt/output quality eval suite
│   └── cli.py                  ← Unified CLI (--web, --no-web, --transport, --host)
├── static/                     ← Modular CSS, JS & 38.7 KB sprite atlas
├── references/                 ← Bilingual markdown knowledge bases (single source of truth)
├── scripts/                    ← build_sprite_atlas.py & sync_skill.py
├── docs/assets/                ← Optimized WebP screenshots
├── tests/                      ← Unit, security, tools, catalog-sync & eval tests
└── server.py                   ← Backward-compatible launcher shim
```

---

## 📄 License

- **Noncommercial / Personal / Educational / Research:** PolyForm Noncommercial License 1.0.0 — see [LICENSE](LICENSE).
- **Commercial / Agency / Startup / Enterprise Use:** **[getadaai.com](https://getadaai.com)**

Developed with ❤️ by **[ADA Creative Co.](https://github.com/adacreativeco)**
