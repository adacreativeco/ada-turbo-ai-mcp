"""ADA Turbo MCP Server — supports both MCP Python SDK v2 (MCPServer) and v1 (FastMCP)."""

from __future__ import annotations

import inspect
import json
from typing import Any

from . import __version__
from .catalog import COMMAND_ALIASES, COMMAND_TO_AGENT, PIPELINES
from .paths import ensure_utf8_stdio, load_dotenv_if_present
from .tools_engine import audit_seo_url, calculate_cfo_metrics, check_brand_domains
from .workflow_manager import (
    BEHAVIOR_RULES,
    BEHAVIOR_RULES_EN,
    WorkflowManager,
    get_brand_profile,
    get_deliverable,
    list_custom_agents,
    list_deliverables,
    log_agent_action,
    read_agent_status,
    save_deliverable,
    set_brand_profile,
    update_deliverable_status,
)

# Configure Windows stdio safely once & load optional .env
ensure_utf8_stdio()
load_dotenv_if_present()

# Dual MCP SDK v2 / v1 compatibility layer
try:
    from mcp.server.mcpserver import Context, MCPServer  # type: ignore[import-not-found]
    MCP_SDK_MAJOR = 2
except ImportError:  # pragma: no cover - fallback for mcp<2
    from mcp.server.fastmcp import Context  # type: ignore[import-not-found]
    from mcp.server.fastmcp import FastMCP as MCPServer  # type: ignore[import-not-found]
    MCP_SDK_MAJOR = 1

try:
    from mcp.types import ToolAnnotations
except ImportError:  # pragma: no cover
    ToolAnnotations = None  # type: ignore[assignment]

APP_URI = "ui://ada-turbo/pixel-office.html"

mcp = MCPServer("ada-turbo")
manager = WorkflowManager()


def _make_annotations(**kwargs: Any) -> Any:
    if ToolAnnotations is None:
        return None
    try:
        return ToolAnnotations(**kwargs)
    except Exception:
        return None


def _tool(
    name: str | None = None,
    title: str | None = None,
    description: str | None = None,
    read_only: bool = False,
    idempotent: bool = False,
    meta: dict[str, Any] | None = None,
):
    """Register an MCP tool safely across MCP SDK v1 and v2 signatures."""
    sig = inspect.signature(mcp.tool)
    params = sig.parameters
    kwargs: dict[str, Any] = {}
    if name is not None and "name" in params:
        kwargs["name"] = name
    if title is not None and "title" in params:
        kwargs["title"] = title
    if description is not None and "description" in params:
        kwargs["description"] = description
    if "annotations" in params:
        ann = _make_annotations(readOnlyHint=read_only, idempotentHint=idempotent)
        if ann is not None:
            kwargs["annotations"] = ann
    if meta is not None and "meta" in params:
        kwargs["meta"] = meta
    return mcp.tool(**kwargs)


def _resource(
    uri: str,
    *,
    name: str | None = None,
    title: str | None = None,
    description: str | None = None,
    mime_type: str | None = None,
    meta: dict[str, Any] | None = None,
):
    """Register an MCP resource safely across MCP SDK v1 and v2 signatures."""
    sig = inspect.signature(mcp.resource)
    params = sig.parameters
    kwargs: dict[str, Any] = {}
    if name is not None and "name" in params:
        kwargs["name"] = name
    if title is not None and "title" in params:
        kwargs["title"] = title
    if description is not None and "description" in params:
        kwargs["description"] = description
    if mime_type is not None and "mime_type" in params:
        kwargs["mime_type"] = mime_type
    if meta is not None and "meta" in params:
        kwargs["meta"] = meta
    return mcp.resource(uri, **kwargs)


# ==============================================================================
# TOOLS
# ==============================================================================

@_tool(
    title="Run ADA Agency Workflow",
    read_only=False,
    idempotent=True,
)
async def ada_workflow(
    komut: str,
    gorev: str = "",
    lang: str = "tr",
    full_reference: bool = False,
    include_deliverables: bool = False,
    ctx: Context | None = None,
) -> str:
    """Return instructions and token-sliced reference format for an ADA agency workflow.

    Supports canonical Turkish commands (e.g. '/copy tagline', '/cfo runway'),
    English aliases (e.g. '/strategy brief', '/seo'), custom agents under
    `.ada-turbo/agents/*.md`, and natural-language free-text tasks.

    Args:
        komut: ADA command, alias, or free-text task description.
        gorev: Optional client/project context.
        lang: Output language ('tr' or 'en'). Default 'tr'.
        full_reference: Set True to return the full department doc instead of sliced agent section.
        include_deliverables: Set True to inject the 3 most recent saved deliverables as context.
    """
    lang_l = lang.lower()
    # Optional graceful MCP elicitation if task context is empty and client supports it
    if not gorev.strip() and komut.strip().startswith("/") and ctx is not None:
        elicit_fn = getattr(ctx, "elicit", None)
        if callable(elicit_fn):
            try:
                from pydantic import BaseModel, Field

                class _OptionalTaskContext(BaseModel):
                    gorev: str = Field(
                        default="",
                        description=(
                            "Client/project context" if lang_l == "en" else "Müşteri/proje bağlamı"
                        ),
                    )

                prompt_msg = (
                    f"Optional client/project context for '{komut}' (skip/cancel to proceed directly):"
                    if lang_l == "en"
                    else f"'{komut}' için opsiyonel müşteri/proje bağlamı (atlamak için iptal edebilirsiniz):"
                )
                elicit_res = await elicit_fn(message=prompt_msg, schema=_OptionalTaskContext)
                data = getattr(elicit_res, "data", None)
                if data is not None and getattr(data, "gorev", ""):
                    gorev = str(data.gorev).strip()
            except Exception:
                pass

    return manager.get_workflow(
        komut,
        gorev,
        log_action=True,
        lang=lang_l,
        full_reference=full_reference,
        include_deliverables=include_deliverables,
    )


@_tool(
    title="Run Multi-Agent Agency Pipeline",
    read_only=False,
    idempotent=False,
)
async def ada_pipeline(
    senaryo: str,
    gorev: str = "",
    lang: str = "tr",
    ctx: Context | None = None,
) -> str:
    """Orchestrate a multi-agent agency pipeline (e.g. 'lansman'/'launch', 'kriz'/'crisis', 'buyume'/'growth', 'yeni-urun'/'new-product', 'icerik-makinesi'/'content-engine').

    Dispatches each role to the Pixel Office meeting room and returns the
    sequential execution plan with sliced references and brand context.
    """
    lang_l = lang.lower()
    report_progress = getattr(ctx, "report_progress", None) if ctx is not None else None
    data = manager.get_pipeline_workflow(senaryo, gorev, lang=lang_l, log_action=True)
    if "error" in data:
        return json.dumps(data, ensure_ascii=False, indent=2)

    steps = data.get("steps", [])
    if callable(report_progress):
        total = max(len(steps), 1)
        for idx, _ in enumerate(steps, 1):
            try:
                maybe_coro = report_progress(idx, total)
                if inspect.isawaitable(maybe_coro):
                    await maybe_coro
            except Exception:
                break

    return data["workflow"]


@_tool(
    title="List ADA Commands, Aliases & Pipelines",
    read_only=True,
    idempotent=True,
)
def ada_komutlar(lang: str = "tr") -> str:
    """List all 26 ADA agency commands, English aliases, custom agents, and multi-agent pipelines."""
    lang_l = lang.lower()
    log_agent_action("Müdür", "/ada_komutlar", "Komut haritası görüntülendi", status="completed")

    title = "# ADA TURBO — COMMAND MAP\n" if lang_l == "en" else "# ADA TURBO — KOMUT HARİTASI\n"
    lines = [title]
    for area in manager.get_commands_list(lang=lang_l):
        lines.append(f"\n## {area['title']}")
        label = "Commands: " if lang_l == "en" else "Komutlar: "
        lines.append(label + ", ".join(area["commands"]))

    lines.append("\n## English Aliases" if lang_l == "en" else "\n## İngilizce Alias'lar")
    lines.append(", ".join(f"`{k}`→`{v}`" for k, v in sorted(COMMAND_ALIASES.items())))

    lines.append("\n## Pipelines" if lang_l == "en" else "\n## Çoklu Ajan Pipeline'ları")
    for p in manager.get_pipelines_list(lang=lang_l):
        aliases = ", ".join(p["aliases"])
        lines.append(f"- **`{p['id']}`** ({aliases}): {p['title']} — {p['description']}")

    lines.append(
        "\n\nUsage: Call `ada_workflow(komut='/copy tagline', gorev='...')` or `ada_pipeline(senaryo='launch', gorev='...')`."
        if lang_l == "en"
        else "\n\nKullanım: `ada_workflow(komut='/copy tagline', gorev='...')` veya `ada_pipeline(senaryo='lansman', gorev='...')` çağır."
    )
    return "\n".join(lines)


@_tool(
    title="Get ADA Core Behavior Rules",
    read_only=True,
    idempotent=True,
)
def ada_kurallar(lang: str = "tr") -> str:
    """Return ADA Turbo's core behavior rules (valid for every task)."""
    log_agent_action("Kurmay Başkanı", "/ada_kurallar", "Temel davranış kuralları görüntülendi", status="completed")
    return BEHAVIOR_RULES_EN if lang.lower() == "en" else BEHAVIOR_RULES


@_tool(
    title="Manage Persistent Brand Profile",
    read_only=False,
    idempotent=True,
)
def ada_marka_profili(action: str = "get", icerik: str = "", scope: str = "project") -> str:
    """Read or update the persistent brand profile (`.ada-turbo/brand.md`) auto-injected into workflows.

    Args:
        action: 'get' to read current profile, 'set' to save/overwrite it.
        icerik: Markdown content when action='set'.
        scope: 'project' (CWD `.ada-turbo/brand.md`) or 'global' (`~/.ada-turbo/brand.md`).
    """
    act = action.strip().lower()
    if act == "set":
        target = set_brand_profile(icerik, scope="global" if scope == "global" else "project")
        return json.dumps({"saved": True, "path": str(target)}, ensure_ascii=False)
    content, path = get_brand_profile()
    return json.dumps(
        {"path": str(path) if path else None, "content": content},
        ensure_ascii=False,
        indent=2,
    )


@_tool(
    title="Get Recent Agent Activity History",
    read_only=True,
    idempotent=True,
)
def ada_gecmis(limit: int = 10) -> str:
    """Return recent agent actions and current active status from runtime state."""
    data = read_agent_status()
    data["history"] = data.get("history", [])[: max(1, min(limit, 40))]
    return json.dumps(data, ensure_ascii=False, indent=2)


@_tool(
    title="Manage Saved Agency Deliverables",
    read_only=False,
    idempotent=False,
)
def ada_deliverables(
    action: str = "list",
    deliverable_id: str = "",
    status: str = "",
    agent: str = "Müdür",
    command: str = "/mudur",
    task: str = "",
    markdown: str = "",
) -> str:
    """List, retrieve, save, or update status (draft/qc/approved) of real saved deliverables."""
    act = action.strip().lower()
    if act == "list":
        return json.dumps(
            list_deliverables(limit=25, status=status or None),
            ensure_ascii=False,
            indent=2,
        )
    if act == "get":
        item = get_deliverable(deliverable_id)
        return json.dumps(item or {"error": "Deliverable not found"}, ensure_ascii=False, indent=2)
    if act == "save":
        if not markdown.strip():
            return json.dumps({"error": "markdown is required for action='save'"}, ensure_ascii=False)
        saved = save_deliverable(
            agent=agent,
            command=command,
            task=task,
            markdown=markdown,
            provider="mcp",
            model="ide-agent",
            status=status or "draft",
        )
        log_agent_action(agent, command, task, status="completed", deliverable_id=saved["id"])
        return json.dumps(saved, ensure_ascii=False, indent=2)
    if act in ("status", "update"):
        updated = update_deliverable_status(deliverable_id, status)
        return json.dumps(updated or {"error": "Deliverable not found"}, ensure_ascii=False, indent=2)
    return json.dumps({"error": f"Unknown action '{action}'. Use list/get/save/status."}, ensure_ascii=False)


@_tool(
    title="Deterministic CFO Financial Calculator",
    read_only=True,
    idempotent=True,
)
def ada_cfo_hesapla(mode: str, veri_json: str) -> str:
    """Calculate exact SaaS financial metrics (zero hallucination).

    Args:
        mode: 'mrr', 'unit_economics', 'runway', or 'pnl'.
        veri_json: JSON object string or CSV key,value lines.
            Examples:
            - runway: '{"cash_balance": 2000000, "monthly_revenue": 150000, "monthly_expenses": 260000}'
            - mrr: '{"start_mrr": 100000, "new_mrr": 20000, "expansion_mrr": 5000, "churn_mrr": 3000}'
            - unit_economics: '{"arpu": 120, "gross_margin_pct": 80, "monthly_churn_pct": 2.5, "cac": 900}'
            - pnl: '{"revenue": 500000, "cogs": 80000, "opex": 290000}'
    """
    log_agent_action("CFO", f"/cfo {mode}", "Deterministik finans hesabı", status="completed")
    try:
        res = calculate_cfo_metrics(mode, veri_json)
        return json.dumps(res, ensure_ascii=False, indent=2)
    except Exception as exc:
        return json.dumps({"error": str(exc)}, ensure_ascii=False)


@_tool(
    title="Live URL SEO Auditor",
    read_only=True,
    idempotent=True,
)
def ada_seo_denetle(url: str) -> str:
    """Audit a public URL for title, meta description, canonical, H1, OG tags, image alt, robots.txt, and sitemap.xml."""
    log_agent_action("SEO", "/seo-altyapisi", f"SEO denetimi: {url}", status="started")
    res = audit_seo_url(url)
    log_agent_action("SEO", "/seo-altyapisi", f"SEO denetimi: {url}", status="completed")
    return json.dumps(res, ensure_ascii=False, indent=2)


@_tool(
    title="Brand Domain & Handle DNS Check",
    read_only=True,
    idempotent=True,
)
def ada_marka_domain_kontrol(isimler: list[str], tlds: list[str] | None = None) -> str:
    """Check preliminary DNS status for candidate brand names across common TLDs (.com, .co, .ai, .io, .com.tr)."""
    log_agent_action("Marka Stratejisti", "/marka naming", f"Domain kontrolü: {', '.join(isimler[:5])}", status="completed")
    res = check_brand_domains(isimler, tlds=tlds)
    return json.dumps(res, ensure_ascii=False, indent=2)


@_tool(
    name="ada_ofis",
    title="ADA Pixel Office",
    read_only=True,
    idempotent=True,
    meta={
        "ui": {"resourceUri": APP_URI},
        "com.google.antigravity/ui": {
            "entrypoints": [
                {"type": "aux_pane", "title": "ADA Pixel Office", "hideFloatingComposer": True},
                {"type": "global", "title": "ADA Pixel Office"},
            ]
        },
    },
)
def ada_ofis(lang: str = "tr") -> dict[str, Any]:
    """Open the embedded ADA Turbo Pixel Office MCP App view with live status, pipelines, and deliverables."""
    status = read_agent_status()
    return {
        "lang": lang.lower(),
        "status": status,
        "pipelines": manager.get_pipelines_list(lang=lang.lower()),
        "deliverables": list_deliverables(limit=12),
        "custom_agents": list_custom_agents(),
        "total_agents": len(COMMAND_TO_AGENT),
    }


# ==============================================================================
# RESOURCES (INCLUDING MCP APP UI RESOURCE)
# ==============================================================================

@_resource("ada://kurallar", title="ADA Core Rules (TR)")
def kurallar_resource() -> str:
    """ADA Turbo core behavior rules (Turkish)."""
    return BEHAVIOR_RULES


@_resource("ada://kurallar/{lang}", title="ADA Core Rules (TR/EN)")
def kurallar_lang_resource(lang: str) -> str:
    """ADA Turbo core behavior rules by language ('tr' or 'en')."""
    return BEHAVIOR_RULES_EN if lang.lower() == "en" else BEHAVIOR_RULES


@_resource("ada://referans/{slug}", title="ADA Reference Base (TR)")
def referans_resource(slug: str) -> str:
    """Reference knowledge base for a department slug (whitelisted)."""
    return manager.load_reference(slug, lang="tr")


@_resource("ada://referans/{slug}/{lang}", title="ADA Reference Base (TR/EN)")
def referans_lang_resource(slug: str, lang: str) -> str:
    """Reference knowledge base for a department slug in 'tr' or 'en' (whitelisted)."""
    return manager.load_reference(slug, lang=lang.lower())


@_resource("ada://status", title="ADA Runtime Status", mime_type="application/json")
def status_resource() -> str:
    """Current runtime status and recent activity history JSON."""
    return json.dumps(read_agent_status(), ensure_ascii=False, indent=2)


@_resource("ada://brand", title="ADA Brand Profile", mime_type="text/markdown")
def brand_resource() -> str:
    """Current persistent brand.md profile."""
    content, _ = get_brand_profile()
    return content or "# Brand Profile\n\n(Not configured yet. Use `ada_marka_profili` to set.)"


@_resource("ada://deliverables", title="ADA Deliverables", mime_type="application/json")
def deliverables_resource() -> str:
    """List of saved agency deliverables and approval statuses."""
    return json.dumps(list_deliverables(limit=25), ensure_ascii=False, indent=2)


@_resource(
    APP_URI,
    name="ADA Pixel Office App",
    title="ADA Pixel Office",
    mime_type="text/html;profile=mcp-app",
    meta={"ui": {"prefersBorder": False}},
)
def pixel_office_mcp_app() -> str:
    """Self-contained dark-studio HTML MCP App view (zero external scripts/CDNs)."""
    import html as html_lib

    status = read_agent_status()
    deliverables = list_deliverables(limit=12)
    custom_agents = list_custom_agents()
    history = status.get("history", [])[:10]
    active = status.get("active_agent") or "Idle"
    is_busy = bool(status.get("active_agent"))

    all_delivs = list_deliverables(limit=100)
    cnt_draft = sum(1 for d in all_delivs if d.get("status", "draft") == "draft")
    cnt_qc = sum(1 for d in all_delivs if d.get("status") == "qc")
    cnt_approved = sum(1 for d in all_delivs if d.get("status") == "approved")

    hist_rows = "".join(
        f"<div class='row'>"
        f"<div class='row-head'>"
        f"<span class='row-title'>{html_lib.escape(str(h.get('agent', '')))}</span>"
        f"<span class='badge st-{html_lib.escape(str(h.get('status', 'ok')))}'>{html_lib.escape(str(h.get('status', 'ok')).upper())}</span>"
        f"</div>"
        f"<code class='cmd'>{html_lib.escape(str(h.get('command', '')))}</code>"
        f"<div class='task'>{html_lib.escape(str(h.get('task', '')) or '—')}</div>"
        f"</div>"
        for h in history
    ) or "<div class='empty'>No recent activity yet.</div>"

    deliv_rows = "".join(
        f"<div class='row'>"
        f"<div class='row-head'>"
        f"<span class='row-title'>{html_lib.escape(str(d.get('agent', '')))}</span>"
        f"<span class='badge st-{html_lib.escape(str(d.get('status', 'draft')))}'>{html_lib.escape(str(d.get('status', 'draft')).upper())}</span>"
        f"</div>"
        f"<code class='cmd'>{html_lib.escape(str(d.get('command', '')))}</code>"
        f"<div class='task'>{html_lib.escape(str(d.get('task', ''))[:80] or '—')}</div>"
        f"</div>"
        for d in deliverables
    ) or "<div class='empty'>No saved deliverables yet.</div>"

    pipe_rows = "".join(
        f"<div class='pipe'>"
        f"<div class='pipe-head'><code class='cmd'>/{html_lib.escape(k)}</code>"
        f"<span class='pipe-steps'>{len(v['steps'])} steps</span></div>"
        f"<div class='pipe-title'>{html_lib.escape(v['title_en'])}</div>"
        f"</div>"
        for k, v in PIPELINES.items()
    )

    dot_cls = "dot busy" if is_busy else "dot"
    ver = html_lib.escape(__version__)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>ADA Turbo v{ver} — Agency OS</title>
<style>
  :root {{
    --bg: #0c0e13;
    --panel: #12151d;
    --surface: #181c26;
    --border: #252b3b;
    --text: #e6eaf2;
    --muted: #98a2b8;
    --dim: #646f85;
    --accent: #f59e0b;
    --accent-soft: rgba(245, 158, 11, 0.12);
    --ok: #22c55e;
    --qc: #38bdf8;
    --ui: -apple-system, BlinkMacSystemFont, 'Segoe UI', Inter, system-ui, sans-serif;
    --mono: ui-monospace, 'JetBrains Mono', SFMono-Regular, Menlo, Consolas, monospace;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ background: var(--bg); color: var(--text); font-family: var(--ui); padding: 16px; line-height: 1.45; }}
  .header {{
    display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap;
    background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 12px 16px; margin-bottom: 12px;
  }}
  .brand {{ display: flex; align-items: center; gap: 10px; }}
  .logo {{
    width: 30px; height: 30px; border-radius: 7px; background: var(--accent-soft);
    border: 1px solid rgba(245, 158, 11, 0.35); display: grid; place-items: center; color: var(--accent);
  }}
  .title {{ font-size: 15px; font-weight: 700; letter-spacing: -0.02em; display: flex; align-items: center; gap: 7px; }}
  .ver {{
    font-family: var(--mono); font-size: 10px; font-weight: 600; color: var(--accent);
    background: var(--accent-soft); border: 1px solid rgba(245, 158, 11, 0.25); padding: 1px 6px; border-radius: 4px;
  }}
  .sub {{ font-size: 11px; color: var(--dim); margin-top: 1px; }}
  .status-pill {{
    display: inline-flex; align-items: center; gap: 6px; font-size: 11.5px; color: var(--muted);
    background: var(--surface); border: 1px solid var(--border); border-radius: 99px; padding: 4px 10px;
  }}
  .dot {{ width: 7px; height: 7px; border-radius: 99px; background: var(--ok); }}
  .dot.busy {{ background: var(--accent); }}
  .kpis {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; margin-bottom: 12px; }}
  .kpi {{
    background: var(--panel); border: 1px solid var(--border); border-radius: 9px; padding: 10px 12px;
  }}
  .kpi-label {{ font-size: 10.5px; text-transform: uppercase; letter-spacing: 0.04em; color: var(--dim); }}
  .kpi-val {{ font-size: 18px; font-weight: 700; margin-top: 2px; color: var(--text); }}
  .kpi-sub {{ font-size: 10.5px; color: var(--muted); margin-top: 2px; font-family: var(--mono); }}
  .grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-bottom: 12px; }}
  .card {{
    background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 14px;
  }}
  .card h2 {{
    font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em;
    color: var(--muted); margin-bottom: 10px; padding-bottom: 7px; border-bottom: 1px solid var(--border);
  }}
  .row {{
    background: var(--surface); border: 1px solid var(--border); border-radius: 7px;
    padding: 8px 10px; margin-bottom: 7px;
  }}
  .row:last-child {{ margin-bottom: 0; }}
  .row-head {{ display: flex; align-items: center; justify-content: space-between; gap: 8px; }}
  .row-title {{ font-size: 12px; font-weight: 600; color: var(--text); }}
  .cmd {{ font-family: var(--mono); font-size: 10.5px; color: var(--accent); display: inline-block; margin-top: 2px; }}
  .task {{ font-size: 11px; color: var(--muted); margin-top: 2px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
  .badge {{
    font-family: var(--mono); font-size: 9.5px; font-weight: 600; padding: 2px 6px; border-radius: 4px;
    border: 1px solid var(--border); background: var(--panel); color: var(--muted);
  }}
  .st-draft {{ color: var(--accent); border-color: rgba(245, 158, 11, 0.35); }}
  .st-qc {{ color: var(--qc); border-color: rgba(56, 189, 248, 0.35); }}
  .st-approved, .st-completed {{ color: var(--ok); border-color: rgba(34, 197, 94, 0.35); }}
  .st-started {{ color: var(--accent); border-color: rgba(245, 158, 11, 0.35); }}
  .pipes {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(190px, 1fr)); gap: 8px; }}
  .pipe {{
    background: var(--surface); border: 1px solid var(--border); border-radius: 7px; padding: 9px 10px;
  }}
  .pipe-head {{ display: flex; align-items: center; justify-content: space-between; gap: 6px; }}
  .pipe-steps {{ font-family: var(--mono); font-size: 10px; color: var(--dim); }}
  .pipe-title {{ font-size: 11.5px; color: var(--text); margin-top: 4px; }}
  .empty {{ font-size: 11.5px; color: var(--dim); padding: 10px 2px; }}
  .footer {{
    font-size: 11px; color: var(--dim); display: flex; justify-content: space-between; flex-wrap: wrap; gap: 8px; padding: 4px 2px 0;
  }}
  .footer a {{ color: var(--accent); text-decoration: none; }}
  .footer a:hover {{ text-decoration: underline; }}
  @media (max-width: 640px) {{
    .grid {{ grid-template-columns: 1fr; }}
    .kpis {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
  }}
</style>
</head>
<body>
  <div class="header">
    <div class="brand">
      <div class="logo">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><polygon points="12,3 22,20 2,20"/></svg>
      </div>
      <div>
        <div class="title">ADA Turbo <span class="ver">v{ver}</span></div>
        <div class="sub">Agency OS · {len(COMMAND_TO_AGENT)} AI Roles · MCP App</div>
      </div>
    </div>
    <div class="status-pill"><span class="{dot_cls}"></span><span>{html_lib.escape(str(active))}</span></div>
  </div>

  <div class="kpis">
    <div class="kpi">
      <div class="kpi-label">Roles</div>
      <div class="kpi-val">{len(COMMAND_TO_AGENT)}</div>
      <div class="kpi-sub">+{len(custom_agents)} custom</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Deliverables</div>
      <div class="kpi-val">{len(all_delivs)}</div>
      <div class="kpi-sub">D:{cnt_draft} Q:{cnt_qc} A:{cnt_approved}</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Pipelines</div>
      <div class="kpi-val">{len(PIPELINES)}</div>
      <div class="kpi-sub">multi-agent</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Events</div>
      <div class="kpi-val">{len(status.get('history', []))}</div>
      <div class="kpi-sub">recent log</div>
    </div>
  </div>

  <div class="grid">
    <div class="card">
      <h2>Recent Activity</h2>
      {hist_rows}
    </div>
    <div class="card">
      <h2>Deliverables Board</h2>
      {deliv_rows}
    </div>
  </div>

  <div class="card">
    <h2>Multi-Agent Pipelines</h2>
    <div class="pipes">{pipe_rows}</div>
  </div>

  <div class="footer">
    <span>ADA Creative Co. · Noncommercial License (PolyForm)</span>
    <span>Commercial use: <a href="https://getadaai.com" target="_blank" rel="noopener">getadaai.com</a></span>
  </div>
</body>
</html>"""


# ==============================================================================
# PROMPTS (GENERIC + 12 DEDICATED SLASH PROMPTS)
# ==============================================================================

@mcp.prompt()
def ada(komut: str, gorev: str = "", lang: str = "tr") -> str:
    """Quickly launch any ADA workflow or English alias."""
    return manager.get_workflow(komut, gorev, log_action=True, lang=lang.lower())


@mcp.prompt()
def strateji_brief(gorev: str, lang: str = "tr") -> str:
    """Generate a 1-page creative strategy brief."""
    return manager.get_workflow("/strateji yaratici-brief", gorev, log_action=True, lang=lang.lower())


@mcp.prompt()
def marka_konumlama(gorev: str, lang: str = "tr") -> str:
    """Create a brand positioning statement and differentiation matrix."""
    return manager.get_workflow("/marka konumlama", gorev, log_action=True, lang=lang.lower())


@mcp.prompt()
def copy_tagline(gorev: str, lang: str = "tr") -> str:
    """Generate tagline variations for a brand or product launch."""
    return manager.get_workflow("/copy tagline", gorev, log_action=True, lang=lang.lower())


@mcp.prompt()
def yaratici_konsept(gorev: str, lang: str = "tr") -> str:
    """Develop 3 alternative campaign concept directions."""
    return manager.get_workflow("/yaratici konsept", gorev, log_action=True, lang=lang.lower())


@mcp.prompt()
def cfo_runway(gorev: str, lang: str = "tr") -> str:
    """Build a 4-scenario CFO runway and burn-rate analysis."""
    return manager.get_workflow("/cfo runway", gorev, log_action=True, lang=lang.lower())


@mcp.prompt()
def cfo_mrr(gorev: str, lang: str = "tr") -> str:
    """Analyze monthly MRR movement, NRR, and GRR."""
    return manager.get_workflow("/cfo mrr", gorev, log_action=True, lang=lang.lower())


@mcp.prompt()
def seo_audit(gorev: str, lang: str = "tr") -> str:
    """Run an SEO infrastructure and Core Web Vitals review workflow."""
    return manager.get_workflow("/seo-altyapisi", gorev, log_action=True, lang=lang.lower())


@mcp.prompt()
def growth_deney(gorev: str, lang: str = "tr") -> str:
    """Create an ICE-scored growth experiment backlog."""
    return manager.get_workflow("/growth deney", gorev, log_action=True, lang=lang.lower())


@mcp.prompt()
def sosyal_takvim(gorev: str, lang: str = "tr") -> str:
    """Draft a weekly multi-platform social media content calendar."""
    return manager.get_workflow("/sosyal takvim", gorev, log_action=True, lang=lang.lower())


@mcp.prompt()
def kriz_yanit(gorev: str, lang: str = "tr") -> str:
    """Draft an emergency holding statement and crisis playbook."""
    return manager.get_workflow("/kriz holding-statement", gorev, log_action=True, lang=lang.lower())


@mcp.prompt()
def analitik_rapor(gorev: str, lang: str = "tr") -> str:
    """Prepare a 3-Tier KPI monthly analytics report."""
    return manager.get_workflow("/analitik aylik-rapor", gorev, log_action=True, lang=lang.lower())


@mcp.prompt()
def cto_adr(gorev: str, lang: str = "tr") -> str:
    """Draft an Architecture Decision Record (ADR) and tech debt notes."""
    return manager.get_workflow("/cto mimari-karar", gorev, log_action=True, lang=lang.lower())


def main(transport: str = "stdio", host: str = "127.0.0.1", port: int = 8001) -> None:
    """Start the ADA Turbo MCP server with stdio, streamable-http, or sse transport."""
    t = transport.strip().lower()
    if t == "stdio":
        mcp.run()
        return

    # Remote transports (streamable-http / sse)
    run_sig = inspect.signature(mcp.run)
    if "transport" in run_sig.parameters:
        kwargs: dict[str, Any] = {"transport": t}
        if "host" in run_sig.parameters:
            kwargs["host"] = host
        if "port" in run_sig.parameters:
            kwargs["port"] = port
        # Set settings on SDK v1 FastMCP when supported
        settings = getattr(mcp, "settings", None)
        if settings is not None:
            if hasattr(settings, "host"):
                settings.host = host
            if hasattr(settings, "port"):
                settings.port = port
        mcp.run(**kwargs)
    else:  # pragma: no cover
        mcp.run()


if __name__ == "__main__":
    main()
