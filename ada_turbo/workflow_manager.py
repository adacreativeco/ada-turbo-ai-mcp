"""Workflow routing, section slicing, runtime state, brand profile, custom agents, deliverables & templates."""

from __future__ import annotations

import json
import os
import random
import re
import threading
import time
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable

from .catalog import (
    AGENT_NAME_TO_SLUG,
    AGENT_SLUG_TO_NAME,
    COMMAND_ALIASES,
    COMMAND_MAP,
    COMMAND_TO_AGENT,
    COMMAND_TO_SECTION_HEADINGS,
    COMMAND_TO_SLUG,
    EN_SLUG_TO_TR,
    INTENT_KEYWORDS,
    PIPELINES,
    REFERENCE_TITLES,
    REFERENCE_TITLES_EN,
    SLUG_MAP_EN,
    VALID_REFERENCE_SLUGS,
    resolve_pipeline_key,
)
from .paths import (
    get_brand_profile_paths,
    get_custom_agents_dirs,
    get_deliverables_dir,
    get_references_dir,
    get_status_file,
)

# ==============================================================================
# CORE BEHAVIOR RULES
# ==============================================================================

BEHAVIOR_RULES = """\
## ADA TURBO — TEMEL DAVRANIŞ KURALLARI

1. DOĞRUDAN ÜRET. "Hazırlıyorum" / "Şimdi yapacağım" deme. Hemen çıktıyı yaz.
2. SAHTE VERİ KOYMA. Bilinmeyen sayılar {X}, %Y, ₺Z placeholder ile geçilir.
3. HER ZAMAN MİNİMUM 2-3 VARYASYON (copy, konsept, tagline gibi üretim görevlerinde).
4. ÇIKTI FORMATINI TAKİP ET. Her workflow'un kendi brief/rapor yapısı var — ona uy.
5. TÜRKÇE VARSAYILAN. İçerik İngilizce gerektiriyorsa İngilizce yaz.
6. Müşteri bilgisi yoksa yalnızca gerçekten gerekli 1-2 soruyu sor, sonra üret.

Çıktı kalite kriterleri: brief ile tutarlı, uydurma sayı yok, ilgili format uygulandı,
raporlarda sahip + deadline + aksiyon maddesi var, profesyonel ve dolgusuz Türkçe.
"""

BEHAVIOR_RULES_EN = """\
## ADA TURBO — CORE BEHAVIOR RULES

1. GENERATE DIRECTLY. Do not say "I am preparing" or "I will do it now". Write the output immediately.
2. NO FAKE DATA. Pass unknown numbers with placeholders like {X}, %Y, $Z.
3. ALWAYS AT LEAST 2-3 VARIATIONS (for copywriting, conceptual, tagline, etc. tasks).
4. FOLLOW THE OUTPUT FORMAT. Each workflow has its own brief/report structure — follow it.
5. ENGLISH DEFAULT. (Or Turkish if requested by the user, but default to the language of the request).
6. If client info is missing, ask only 1-2 really necessary questions, then generate.

Output quality criteria: consistent with the brief, no made-up numbers, relevant format applied,
reports have owner + deadline + action items, professional and direct.
"""

# ==============================================================================
# THREAD-SAFE ATOMIC RUNTIME STATE & LISTENERS
# ==============================================================================

ACTION_LISTENERS: list[Callable[[dict[str, Any]], None]] = []
STATE_LOCK = threading.Lock()
DELIVERABLE_LOCK = threading.Lock()
LISTENER_LOCK = threading.Lock()

# Track last in-process event timestamp so the web file watcher does not double-broadcast
_LAST_LOCAL_EVENT_TS: float = 0.0


def get_last_local_event_ts() -> float:
    return _LAST_LOCAL_EVENT_TS


def register_action_listener(callback: Callable[[dict[str, Any]], None]) -> None:
    """Register an in-process listener (e.g. SSE broadcaster) for agent actions."""
    with LISTENER_LOCK:
        if callback not in ACTION_LISTENERS:
            ACTION_LISTENERS.append(callback)


def unregister_action_listener(callback: Callable[[dict[str, Any]], None]) -> None:
    """Remove an action listener."""
    with LISTENER_LOCK:
        if callback in ACTION_LISTENERS:
            ACTION_LISTENERS.remove(callback)


def _atomic_write_text(target: Path, content: str) -> None:
    """Atomically write UTF-8 text via a temporary sibling file and os.replace."""
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target.with_name(f".{target.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    tmp_path.write_text(content, encoding="utf-8")
    os.replace(tmp_path, target)


def read_agent_status() -> dict[str, Any]:
    """Read current runtime status JSON safely."""
    status_file = get_status_file()
    if not status_file.exists():
        return {"active_agent": None, "history": []}
    try:
        data = json.loads(status_file.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data.setdefault("history", [])
            return data
    except Exception:
        pass
    return {"active_agent": None, "history": []}


def log_agent_action(
    agent: str,
    komut: str,
    gorev: str,
    status: str = "started",
    deliverable_id: str | None = None,
    output_preview: str | None = None,
) -> dict[str, Any]:
    """Atomically record an agent lifecycle event and notify listeners.

    ``status`` can be ``"started"``, ``"completed"``, or ``"failed"``.
    """
    global _LAST_LOCAL_EVENT_TS
    timestamp = time.time()
    agent_slug = AGENT_NAME_TO_SLUG.get(agent, _slugify_agent(agent))

    event_payload: dict[str, Any] = {
        "type": "agent_action",
        "agent": agent,
        "agent_slug": agent_slug,
        "command": komut,
        "task": gorev,
        "status": status,
        "timestamp": timestamp,
    }
    if deliverable_id:
        event_payload["deliverable_id"] = deliverable_id
    if output_preview:
        event_payload["output_preview"] = output_preview[:240]

    with STATE_LOCK:
        state = read_agent_status()
        state["active_agent"] = agent if status == "started" else None
        state["command"] = komut
        state["task"] = gorev
        state["status"] = status
        state["timestamp"] = timestamp
        if deliverable_id:
            state["deliverable_id"] = deliverable_id

        history_item = {
            "agent": agent,
            "agent_slug": agent_slug,
            "command": komut,
            "task": gorev,
            "status": status,
            "timestamp": timestamp,
        }
        if deliverable_id:
            history_item["deliverable_id"] = deliverable_id

        history = list(state.get("history", []))
        history.insert(0, history_item)
        state["history"] = history[:40]

        _LAST_LOCAL_EVENT_TS = timestamp
        try:
            _atomic_write_text(
                get_status_file(),
                json.dumps(state, ensure_ascii=False, indent=2),
            )
        except OSError:
            pass

    with LISTENER_LOCK:
        listeners = list(ACTION_LISTENERS)
    for listener in listeners:
        try:
            listener(event_payload)
        except Exception:
            pass

    return event_payload


def _slugify_agent(name: str) -> str:
    """Convert a Turkish agent name to a URL/DOM-safe slug."""
    tr_map = str.maketrans("öüşığçÖÜŞİĞÇ /", "ousigcousigc--")
    s = name.translate(tr_map).lower()
    s = re.sub(r"[^a-z0-9-]+", "-", s)
    s = re.sub(r"-+", "-", s).strip("-")
    return s or "agent"


def get_agent_name(komut: str) -> str:
    """Resolve an incoming command or alias to its Turkish agent display name."""
    if not komut:
        return "CEO / Ürün"
    first = komut.strip().split()[0].lower()
    if not first.startswith("/"):
        first = "/" + first
    first = COMMAND_ALIASES.get(first, first)
    return COMMAND_TO_AGENT.get(first, "CEO / Ürün")


def resolve_agent_name_from_slug(agent_slug: str) -> str:
    """Return canonical agent display name from slug."""
    if not agent_slug:
        return "Ajan"
    if agent_slug in AGENT_SLUG_TO_NAME:
        return AGENT_SLUG_TO_NAME[agent_slug]
    return agent_slug.replace("-", " ").title()


# ==============================================================================
# BRAND PROFILE & CUSTOM AGENTS
# ==============================================================================

def get_brand_profile() -> tuple[str, Path | None]:
    """Load the active brand.md profile (project-local takes precedence over global)."""
    for path in get_brand_profile_paths():
        if path.is_file():
            try:
                content = path.read_text(encoding="utf-8").strip()
                if content:
                    return content, path
            except OSError:
                continue
    return "", None


def set_brand_profile(content: str, scope: str = "project") -> Path:
    """Save brand.md profile in either project (``.ada-turbo/brand.md``) or global scope."""
    paths = get_brand_profile_paths()
    target = paths[0] if scope == "project" else paths[1]
    _atomic_write_text(target, content.strip() + "\n" if content.strip() else "")
    return target


_CUSTOM_AGENT_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,40}$")


def _extract_custom_agent_name(stem: str, text: str) -> str:
    name = stem.replace("-", " ").replace("_", " ").title()
    first_line = next(
        (ln.strip("# ").strip() for ln in text.splitlines() if ln.strip().startswith("#")),
        "",
    )
    return first_line[:60] if first_line else name


def list_custom_agents() -> list[dict[str, str]]:
    """Discover custom user-defined agent markdown files under ``.ada-turbo/agents/``."""
    found: dict[str, dict[str, str]] = {}
    dirs = get_custom_agents_dirs()
    for directory in reversed(dirs):  # project overrides global
        if not directory.is_dir():
            continue
        scope = "project" if directory == dirs[0] else "global"
        for md_file in sorted(directory.glob("*.md")):
            stem = md_file.stem.lower()
            if not _CUSTOM_AGENT_SLUG_RE.match(stem):
                continue
            try:
                text = md_file.read_text(encoding="utf-8")
                name = _extract_custom_agent_name(stem, text)
            except OSError:
                name = stem.replace("-", " ").replace("_", " ").title()
            found[f"/{stem}"] = {
                "command": f"/{stem}",
                "slug": stem,
                "name": name,
                "path": str(md_file),
                "scope": scope,
            }
    return list(found.values())


def get_custom_agent(slug: str) -> dict[str, str] | None:
    """Return metadata and full markdown content for a custom agent slug."""
    norm = (slug or "").strip().lower().lstrip("/")
    if not _CUSTOM_AGENT_SLUG_RE.match(norm):
        return None
    dirs = get_custom_agents_dirs()
    for directory in dirs:  # project first
        md_file = directory / f"{norm}.md"
        if md_file.is_file():
            try:
                content = md_file.read_text(encoding="utf-8")
            except OSError:
                return None
            return {
                "command": f"/{norm}",
                "slug": norm,
                "name": _extract_custom_agent_name(norm, content),
                "content": content,
                "path": str(md_file),
                "scope": "project" if directory == dirs[0] else "global",
            }
    return None


def save_custom_agent(slug: str, content: str, scope: str = "project") -> dict[str, str]:
    """Create or update a custom agent markdown file in project or global scope."""
    norm = (slug or "").strip().lower().lstrip("/")
    if not _CUSTOM_AGENT_SLUG_RE.match(norm):
        raise ValueError(f"Invalid agent slug '{slug}'. Use lowercase letters, digits, '-' or '_'.")
    text = (content or "").strip()
    if not text:
        raise ValueError("Agent instructions content cannot be empty.")
    dirs = get_custom_agents_dirs()
    use_scope = "global" if scope == "global" else "project"
    target_dir = dirs[0] if use_scope == "project" else dirs[1]
    target = target_dir / f"{norm}.md"
    _atomic_write_text(target, text + "\n")
    return {
        "command": f"/{norm}",
        "slug": norm,
        "name": _extract_custom_agent_name(norm, text),
        "path": str(target),
        "scope": use_scope,
    }


def delete_custom_agent(slug: str) -> bool:
    """Delete a custom agent markdown file from project or global scope."""
    norm = (slug or "").strip().lower().lstrip("/")
    if not _CUSTOM_AGENT_SLUG_RE.match(norm):
        raise ValueError(f"Invalid agent slug '{slug}'.")
    removed = False
    for directory in get_custom_agents_dirs():
        md_file = directory / f"{norm}.md"
        if md_file.is_file():
            try:
                md_file.resolve().relative_to(directory.resolve())
                md_file.unlink()
                removed = True
            except (ValueError, OSError):
                continue
    return removed


# ==============================================================================
# DELIVERABLE STORE (REAL OUTPUTS & APPROVAL BOARD)
# ==============================================================================

VALID_DELIVERABLE_STATUSES = frozenset({"draft", "qc", "approved"})


def _load_deliverable_index() -> list[dict[str, Any]]:
    idx_file = get_deliverables_dir() / "index.json"
    if not idx_file.exists():
        return []
    try:
        data = json.loads(idx_file.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _save_deliverable_index(items: list[dict[str, Any]]) -> None:
    idx_file = get_deliverables_dir() / "index.json"
    _atomic_write_text(idx_file, json.dumps(items, ensure_ascii=False, indent=2))


def save_deliverable(
    *,
    agent: str,
    command: str,
    task: str,
    markdown: str,
    agent_slug: str = "",
    provider: str = "builtin",
    model: str = "local-template-engine",
    usage: dict[str, Any] | None = None,
    status: str = "draft",
) -> dict[str, Any]:
    """Persist a generated deliverable markdown file + metadata entry."""
    if status not in VALID_DELIVERABLE_STATUSES:
        status = "draft"
    did = f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
    slug = agent_slug or AGENT_NAME_TO_SLUG.get(agent, _slugify_agent(agent))
    filename = f"{did}_{slug}.md"
    out_dir = get_deliverables_dir()
    md_path = out_dir / filename

    header = (
        f"---\n"
        f"id: {did}\n"
        f"agent: {agent}\n"
        f"command: {command}\n"
        f"status: {status}\n"
        f"provider: {provider}\n"
        f"model: {model}\n"
        f"created_at: {datetime.now().isoformat(timespec='seconds')}\n"
        f"---\n\n"
    )
    meta: dict[str, Any] = {
        "id": did,
        "agent": agent,
        "agent_slug": slug,
        "command": command,
        "task": task,
        "status": status,
        "provider": provider,
        "model": model,
        "usage": usage or {},
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "filename": filename,
        "file_path": str(md_path),
    }

    with DELIVERABLE_LOCK:
        _atomic_write_text(md_path, header + markdown)
        items = _load_deliverable_index()
        items.insert(0, meta)
        _save_deliverable_index(items[:100])

    return {**meta, "markdown": markdown}


def list_deliverables(limit: int = 50, status: str | None = None) -> list[dict[str, Any]]:
    """Return deliverable metadata entries ordered newest-first."""
    items = _load_deliverable_index()
    if status and status in VALID_DELIVERABLE_STATUSES:
        items = [x for x in items if x.get("status") == status]
    return items[: max(1, limit)]


def get_deliverable(deliverable_id: str) -> dict[str, Any] | None:
    """Fetch a deliverable's metadata and markdown content by ID."""
    if not deliverable_id or not re.match(r"^[a-zA-Z0-9_-]+$", deliverable_id):
        return None
    for item in _load_deliverable_index():
        if item.get("id") == deliverable_id:
            fpath = Path(item["file_path"])
            body = ""
            if fpath.is_file():
                raw = fpath.read_text(encoding="utf-8", errors="replace")
                # Strip YAML frontmatter for clean rendering
                if raw.startswith("---\n") and "\n---\n" in raw[4:]:
                    body = raw.split("\n---\n", 1)[1].lstrip("\n")
                else:
                    body = raw
            return {**item, "markdown": body}
    return None


def update_deliverable_status(deliverable_id: str, new_status: str) -> dict[str, Any] | None:
    """Transition a deliverable between ``draft``, ``qc``, and ``approved``."""
    if new_status not in VALID_DELIVERABLE_STATUSES:
        raise ValueError(f"Invalid status '{new_status}'. Use one of: draft, qc, approved.")
    with DELIVERABLE_LOCK:
        items = _load_deliverable_index()
        for item in items:
            if item.get("id") == deliverable_id:
                item["status"] = new_status
                item["updated_at"] = datetime.now().isoformat(timespec="seconds")
                _save_deliverable_index(items)
                return item
    return None


def delete_deliverable(deliverable_id: str) -> bool:
    """Remove a deliverable entry and its markdown file safely by ID."""
    if not deliverable_id or not re.match(r"^[a-zA-Z0-9_-]+$", deliverable_id):
        return False
    out_dir = get_deliverables_dir().resolve()
    with DELIVERABLE_LOCK:
        items = _load_deliverable_index()
        kept: list[dict[str, Any]] = []
        removed_item: dict[str, Any] | None = None
        for item in items:
            if removed_item is None and item.get("id") == deliverable_id:
                removed_item = item
            else:
                kept.append(item)
        if removed_item is None:
            return False
        fpath_raw = removed_item.get("file_path", "")
        if fpath_raw:
            try:
                fpath = Path(fpath_raw).resolve()
                fpath.relative_to(out_dir)
                if fpath.is_file():
                    fpath.unlink()
            except (ValueError, OSError):
                pass
        _save_deliverable_index(kept)
        return True


# ==============================================================================
# ENGLISH TRANSLATION HELPER (FOR BUILTIN DEMO OUTPUTS)
# ==============================================================================

def _due(days: int) -> str:
    """Return a dynamic deadline date formatted as DD.MM.YYYY."""
    return (datetime.now() + timedelta(days=days)).strftime("%d.%m.%Y")


def translate_to_english(text: str) -> str:
    """Translate built-in Turkish template outputs cleanly into English."""
    replacements = [
        # Headers & agent outputs
        ("CFO MRR Hareketi ve Gelir Analizi", "CFO MRR Movement & Revenue Analysis"),
        ("CFO Birim Ekonomi Analiz Raporu", "CFO Unit Economics Analysis Report"),
        ("CFO Fiyatlandırma ve Paket Analizi", "CFO Pricing & Packaging Analysis"),
        ("CFO Gelir ve Gider Tablosu (P&L)", "CFO Profit and Loss Statement (P&L)"),
        ("CFO Runway & Burn Rate Raporu", "CFO Runway & Burn Rate Report"),
        ("Copywriter Çıktısı: Tagline Varyasyonları", "Copywriter Output: Tagline Variations"),
        ("Copywriter Çıktısı: Headline A/B Test Havuzu", "Copywriter Output: Headline A/B Test Pool"),
        ("Copywriter Çıktısı: Landing Page Body Copy", "Copywriter Output: Landing Page Body Copy"),
        ("Copywriter Çıktısı: 30 Saniyelik Reklam Scripti", "Copywriter Output: 30-Second Ad Script"),
        ("Copywriter Çıktısı: LinkedIn Lansman Postu", "Copywriter Output: LinkedIn Launch Post"),
        ("Strateji Direktörü Çıktısı: Yaratıcı Brief", "Strategy Director Output: Creative Brief"),
        ("Yaratıcı Brief:", "Creative Brief:"),
        ("Yaratıcı Konsept Yönleri:", "Creative Concept Directions:"),
        ("Strateji QC (Kalite Kontrol) Raporu:", "Strategy QC (Quality Control) Report:"),
        ("CTO Mimari Karar Belgesi", "CTO Architecture Decision Record"),
        ("SEO Core Web Vitals Raporu:", "SEO Core Web Vitals Report:"),
        ("Art Director Tasarım Sistemi & Key Visual Rehberi:", "Art Director Design System & Key Visual Guide:"),
        ("Yapımcı Reklam Prodüksiyon Bütçe Planı:", "Producer Commercial Production Budget Plan:"),
        ("Performans Pazarlama Raporu:", "Performance Marketing Report:"),
        ("E-posta / CRM Hoş Geldin Otomasyon Serisi:", "Email / CRM Welcome Automation Sequence:"),
        ("Proje Yönetim Planı & Yol Haritası:", "Project Management Plan & Roadmap:"),
        ("PR Basın Bülteni:", "PR Press Release:"),
        ("Analitik Veri Raporu:", "Analytics Data Report:"),
        ("Müşteri Başarısı (CS) Sağlık Skoru Raporu:", "Customer Success (CS) Health Score Report:"),
        ("Marka Manifestosu:", "Brand Manifesto:"),
        ("Marka Konumlama Raporu:", "Brand Positioning Report:"),
        ("Yaratıcı Brief Dağıtım Paketi:", "Creative Brief Distribution Package:"),
        ("Yaratıcı Konsept Alternatifleri:", "Creative Concept Alternatives:"),
        ("Growth Hacker Hacking & A/B Test Planı:", "Growth Hacker Experiment & A/B Test Plan:"),
        ("Sosyal Medya İçerik Planı & Takvimi:", "Social Media Content Plan & Calendar:"),
        ("İçerik Atomizasyon & SEO Strateji Planı:", "Content Atomization & SEO Strategy Plan:"),
        ("Influencer Vetting & Bütçe Dağılım Raporu:", "Influencer Vetting & Budget Allocation Report:"),
        ("Medya Planlama Bütçe & Kanal Dağılımı:", "Media Planning Budget & Channel Mix:"),
        ("Haftalık Müşteri Status Raporu:", "Weekly Client Status Report:"),
        ("Müşteri Brief Kayıt Belgesi:", "Client Brief Intake Record:"),
        ("Kriz İletişimi Acil Durum Eylem Planı:", "Crisis Communications Emergency Action Plan:"),
        ("CEO & Ürün Yol Haritası (Roadmap):", "CEO & Product Roadmap:"),
        ("Kurmay Başkanı OKR Sync ve Çelişki Çözüm Raporu:", "Chief of Staff OKR Sync & Conflict Resolution:"),
        ("İstihbarat Rakip Analizi & Pazar Haritalama:", "Intelligence Competitor Analysis & Market Mapping:"),
        ("Ajans Haftalık Rapor & Müdür Genel Özeti:", "Agency Weekly Report & Manager Summary:"),
        # CFO body
        ("Sağlıklı (Net Pozitif Büyüme)", "Healthy (Net Positive Growth)"),
        ("Aylık MRR Akış Tablosu (Mevcut Dönem)", "Monthly MRR Flow Table (Current Period)"),
        ("Başlangıç MRR (Beginning MRR)", "Beginning MRR"),
        ("Yeni Satış MRR (New Business)", "New Business MRR"),
        ("Genişleme MRR (Expansion)", "Expansion MRR"),
        ("Yeniden Aktivasyon MRR (Reactivation)", "Reactivation MRR"),
        ("Daralma MRR (Contraction)", "Contraction MRR"),
        ("Churn MRR (İptal)", "Churn MRR (Cancellation)"),
        ("Bitiş MRR (Ending MRR)", "Ending MRR"),
        ("Net Değişim & Büyüme Metrikleri", "Net Change & Growth Metrics"),
        ("Net MRR Değişimi", "Net MRR Change"),
        ("Net Gelir Elde Tutma (NRR)", "Net Revenue Retention (NRR)"),
        ("Brüt Gelir Elde Tutma (GRR)", "Gross Revenue Retention (GRR)"),
        ("Mükemmel SaaS Metrikleri (LTV:CAC > 3x)", "Strong SaaS Metrics (LTV:CAC > 3x)"),
        ("Birim Ekonomi Metrikleri", "Unit Economics Metrics"),
        ("Ortalama Müşteri Edinme Maliyeti (CAC)", "Customer Acquisition Cost (CAC)"),
        ("Ortalama Kullanıcı Başına Gelir (ARPU)", "Average Revenue Per User (ARPU)"),
        ("Brüt Kar Marjı (Gross Margin)", "Gross Margin"),
        ("Aylık Müşteri Kayıp Oranı (Churn)", "Monthly Customer Churn Rate"),
        ("Müşteri Ömür Boyu Değeri (LTV)", "Customer Lifetime Value (LTV)"),
        ("Verimlilik Analizi", "Efficiency Analysis"),
        ("LTV:CAC Oranı", "LTV:CAC Ratio"),
        ("CAC Geri Ödeme Süresi (Payback Period)", "CAC Payback Period"),
        ("Gelir / Gider Özeti", "Revenue / Expense Summary"),
        ("Toplam Brüt Gelir (Revenue)", "Total Gross Revenue"),
        ("Satılan Malın Maliyeti (COGS)", "Cost of Goods Sold (COGS)"),
        ("Brüt Kar (Gross Profit)", "Gross Profit"),
        ("Operasyonel Giderler (OpEx)", "Operating Expenses (OpEx)"),
        ("Finansal Metrikler (Mevcut Durum)", "Financial Metrics (Current Snapshot)"),
        ("Mevcut Kasa (Cash Balance)", "Cash Balance"),
        ("Aylık Net Burn Rate (Net Zarar)", "Monthly Net Burn Rate"),
        ("Aylık Gelir (MRR)", "Monthly Revenue (MRR)"),
        ("Aylık Gider (OpEx)", "Monthly Expenses (OpEx)"),
        ("Senaryo Modelleri", "Scenario Models"),
        ("Statik (Mevcut Hız)", "Static (Current Burn)"),
        ("Tasarruf Modeli", "Savings Model"),
        ("Agresif Büyüme Modeli", "Aggressive Growth Model"),
        ("Kriz Senaryosu", "Crisis Scenario"),
        # Copy & General phrases
        ("Aksiyon Listesi", "Action List"),
        ("Aksiyon Maddeleri", "Action Items"),
        ("Hazırlayan:", "Prepared by:"),
        ("Müşteri / Ürün:", "Client / Product:"),
        ("Değerlendiren:", "Reviewed by:"),
        ("Hedef Ürün:", "Target Product:"),
        ("Marka Tonu:", "Brand Tone:"),
        ("İstenen Varyasyon Sayısı:", "Requested Variations:"),
        ("Açıklama:", "Description:"),
        ("Hedef Kitle:", "Target Audience:"),
        ("Sektör:", "Industry:"),
        ("Dönem:", "Period:"),
        ("Teknoloji Seçimi:", "Selected Stack:"),
        ("Toplam Bütçe:", "Total Budget:"),
        ("Proje Sahibi:", "Project Owner:"),
        ("Çalıştırılan Görev", "Executed Task"),
        ("Bulgular ve Analiz", "Findings & Analysis"),
        ("Aksiyon Planı ve Teslimat", "Action Plan & Delivery"),
        ("Aktif Komut:", "Active Command:"),
        ("DEMO / ÇEVRİMDIŞI ŞABLON", "DEMO / OFFLINE TEMPLATE"),
        ("Bu çıktı illüstratif şablon verileri içerir.", "This output contains illustrative template data."),
        ("Sahip:", "Owner:"),
        ("Durum:", "Status:"),
        ("Term:", "Due:"),
        ("Varyasyon", "Variation"),
        ("Öneri:", "Recommendation:"),
        ("Sağlıklı", "Healthy"),
        ("Plan yapmaya başla", "Start planning"),
        ("Yatırım turu başlat", "Start fundraising"),
        ("Kapatma kararı zamanı", "Critical runway warning"),
        ("Sonsuz", "Infinite"),
        ("Hızlı", "Fast"),
        ("İyi", "Good"),
        ("Kötü", "Needs work"),
        (" ay", " months"),
    ]
    out = text
    for tr_str, en_str in replacements:
        if tr_str in ("İyi", "Kötü"):
            out = re.sub(rf"\b{re.escape(tr_str)}\b", en_str, out)
        else:
            out = out.replace(tr_str, en_str)
    return out


# ==============================================================================
# WORKFLOW MANAGER
# ==============================================================================

class WorkflowManager:
    def __init__(self, references_dir: Path | None = None):
        self.references_dir = Path(references_dir) if references_dir is not None else get_references_dir()

    def load_reference(self, slug: str, lang: str = "tr") -> str:
        """Read a department reference markdown file with strict whitelist validation."""
        if not isinstance(slug, str):
            return "[HATA] Geçersiz referans slug."
        raw = slug.strip().lower()
        # Reject any path separators or traversal attempts immediately
        if not raw or "/" in raw or "\\" in raw or ".." in raw:
            return f"[HATA] Geçersiz referans slug: {slug}"

        canonical_slug = raw if raw in VALID_REFERENCE_SLUGS else EN_SLUG_TO_TR.get(raw)
        if canonical_slug is None or canonical_slug not in VALID_REFERENCE_SLUGS:
            return f"[HATA] Referans dosyası bulunamadı: {slug}"

        filename = f"{SLUG_MAP_EN[canonical_slug]}.md" if lang == "en" else f"{canonical_slug}.md"
        base_dir = self.references_dir.resolve()
        path = (base_dir / filename).resolve()
        if not path.exists():
            path = (base_dir / f"{canonical_slug}.md").resolve()

        # Final containment check
        try:
            path.relative_to(base_dir)
        except ValueError:
            return f"[HATA] Geçersiz referans yolu: {slug}"

        if not path.is_file():
            return f"[HATA] Referans dosyası bulunamadı: {filename}"
        try:
            return path.read_text(encoding="utf-8")
        except Exception as exc:
            return f"[HATA] Referans dosyası okunurken hata oluştu: {exc}"

    def load_agent_section(self, slug: str, canonical_cmd: str, lang: str = "tr") -> str:
        """Slice ONLY the requested agent's H2 section to save ~65-80% prompt tokens."""
        full_text = self.load_reference(slug, lang=lang)
        if full_text.startswith("[HATA]"):
            return full_text

        headings_cfg = COMMAND_TO_SECTION_HEADINGS.get(canonical_cmd)
        if not headings_cfg:
            return full_text
        targets = headings_cfg.get("en" if lang == "en" else "tr", ())
        if not targets:
            return full_text

        lines = full_text.splitlines()
        in_code = False
        sections: list[tuple[str, int, int]] = []
        current_title: str | None = None
        current_start = 0

        for idx, line in enumerate(lines):
            if line.strip().startswith("```"):
                in_code = not in_code
                continue
            if not in_code and line.startswith("## "):
                if current_title is not None:
                    sections.append((current_title, current_start, idx))
                current_title = line[3:].strip()
                current_start = idx
        if current_title is not None:
            sections.append((current_title, current_start, len(lines)))

        for target in targets:
            target_l = target.lower()
            for title, start, end in sections:
                if title.lower() == target_l or title.lower().startswith(target_l):
                    return "\n".join(lines[start:end]).strip()

        return full_text

    def resolve_command_full(self, komut: str) -> tuple[str | None, str | None, Path | None]:
        """Resolve canonical command, alias, custom user agent, or free-text intent.

        Returns ``(canonical_cmd, department_slug, custom_agent_md_path)``.
        """
        if not komut or not komut.strip():
            return None, None, None

        stripped = komut.strip()
        first = stripped.split()[0].lower()
        normalized = first if first.startswith("/") else f"/{first}"

        # 1. Exact canonical command
        if normalized in COMMAND_MAP:
            return normalized, COMMAND_MAP[normalized], None

        # 2. English / shorthand alias
        if normalized in COMMAND_ALIASES:
            canonical = COMMAND_ALIASES[normalized]
            return canonical, COMMAND_MAP[canonical], None

        # 3. Custom user agent (.ada-turbo/agents/*.md)
        for custom in list_custom_agents():
            if custom["command"] == normalized:
                return custom["command"], custom["slug"], Path(custom["path"])

        # 4. Free-text natural-language intent matching (skip explicit unknown /slash commands)
        if not first.startswith("/"):
            text_l = stripped.lower()
            best_cmd: str | None = None
            best_score = 0
            for cmd, keywords in INTENT_KEYWORDS.items():
                score = 0
                for kw in keywords:
                    if kw in text_l:
                        # Prefer more specific multi-word matches
                        score += 2 if " " in kw else 1
                if score > best_score:
                    best_score = score
                    best_cmd = cmd
            if best_cmd and best_score >= 1:
                return best_cmd, COMMAND_MAP[best_cmd], None

        return None, None, None

    def resolve_command(self, komut: str) -> str | None:
        """Resolve a command, alias, or free-text task to its reference department slug."""
        _, slug, _ = self.resolve_command_full(komut)
        return slug

    def get_workflow(
        self,
        komut: str,
        gorev: str = "",
        log_action: bool = True,
        lang: str = "tr",
        full_reference: bool = False,
        include_deliverables: bool = False,
    ) -> str:
        """Return ready-to-execute instructions and sliced reference format for a command."""
        canonical_cmd, slug, custom_path = self.resolve_command_full(komut)

        # If komut was free-text without an explicit /command, use it as task context too
        effective_task = gorev.strip()
        if not effective_task and komut and not komut.strip().startswith("/"):
            effective_task = komut.strip()

        if canonical_cmd is None or slug is None:
            if lang == "en":
                return (
                    f"'{komut}' could not be resolved to a known ADA command.\n\n"
                    "Call the 'ada_komutlar' tool to see all commands, English aliases, and pipelines. "
                    "Command format: /strateji (/strategy), /marka (/brand), /copy, /art, /yapim (/producer), "
                    "/performans (/performance), /seo-altyapisi (/seo), /email, /growth, /sosyal (/social), "
                    "/icerik (/content), /influencer, /medya (/media), /hesap (/account), /proje (/project), "
                    "/cs, /kriz (/crisis), /pr, /analitik (/analytics), /cfo, /ceo, /cto, /cos, /intel, /mudur"
                )
            return (
                f"'{komut}' bilinen bir ADA komutuna eşlenemedi.\n\n"
                "Komut listesini görmek için 'ada_komutlar' aracını çağır. "
                "Komut formatı: /strateji, /marka, /copy, /art, /yapim, /performans, /seo-altyapisi, "
                "/email, /growth, /sosyal, /icerik, /influencer, /medya, /hesap, /proje, "
                "/cs, /kriz, /pr, /analitik, /cfo, /ceo, /cto, /cos, /intel, /mudur"
            )

        if custom_path is not None:
            agent_name = custom_path.stem.replace("-", " ").title()
            reference = custom_path.read_text(encoding="utf-8", errors="replace")
            field_title = f"Custom Agent: {agent_name}"
        else:
            agent_name = COMMAND_TO_AGENT.get(canonical_cmd, "CEO / Ürün")
            if full_reference:
                reference = self.load_reference(slug, lang=lang)
            else:
                reference = self.load_agent_section(slug, canonical_cmd, lang=lang)
            field_title = (
                REFERENCE_TITLES_EN.get(slug, slug)
                if lang == "en"
                else REFERENCE_TITLES.get(slug, slug)
            )

        if log_action:
            log_agent_action(agent_name, komut, effective_task, status="started")

        brand_text, brand_path = get_brand_profile()
        brand_block = ""
        if brand_text:
            label = "BRAND PROFILE" if lang == "en" else "MARKA PROFİLİ"
            src = f" ({brand_path.name})" if brand_path else ""
            brand_block = f"\n## {label}{src}\n{brand_text}\n"

        deliverables_block = ""
        if include_deliverables:
            recent = list_deliverables(limit=3)
            if recent:
                lines = [
                    "## RECENT DELIVERABLES CONTEXT" if lang == "en" else "## SON ÇIKTILAR BAĞLAMI"
                ]
                for item in recent:
                    detail = get_deliverable(item["id"])
                    if detail and detail.get("markdown"):
                        preview = detail["markdown"][:1200]
                        lines.append(
                            f"\n### {item['agent']} ({item['command']}) [{item['status']}]\n{preview}\n"
                        )
                deliverables_block = "\n" + "\n".join(lines) + "\n"

        if lang == "en":
            context_block = f"\n## TASK CONTEXT\n{effective_task}\n" if effective_task else ""
            return (
                f"{BEHAVIOR_RULES_EN}\n"
                f"---\n"
                f"## ACTIVE FIELD: {field_title}\n"
                f"## EXECUTED COMMAND: {komut} (resolved: {canonical_cmd})\n"
                f"{brand_block}"
                f"{context_block}"
                f"{deliverables_block}"
                f"---\n"
                f"## REFERENCE KNOWLEDGE BASE\n\n{reference}\n\n"
                f"---\n"
                f"Generate the output NOW using the format belonging to the '{komut}' command above. "
                "First state which mode you are running, then proceed directly to the output."
            )

        context_block = f"\n## GÖREV BAĞLAMI\n{effective_task}\n" if effective_task else ""
        return (
            f"{BEHAVIOR_RULES}\n"
            f"---\n"
            f"## AKTİF ALAN: {field_title}\n"
            f"## ÇALIŞTIRILAN KOMUT: {komut} (çözümlenen: {canonical_cmd})\n"
            f"{brand_block}"
            f"{context_block}"
            f"{deliverables_block}"
            f"---\n"
            f"## REFERANS BİLGİ TABANI\n\n{reference}\n\n"
            f"---\n"
            f"Yukarıdaki '{komut}' komutuna ait formatı kullanarak çıktıyı ŞİMDİ üret. "
            "Önce hangi modu çalıştırdığını belirt, sonra doğrudan çıktıya geç."
        )

    def get_pipeline_workflow(
        self,
        pipeline_name: str,
        gorev: str = "",
        lang: str = "tr",
        log_action: bool = True,
    ) -> dict[str, Any]:
        """Build a multi-agent orchestration workflow and dispatch Pixel Office animations."""
        key = resolve_pipeline_key(pipeline_name)
        if not key:
            available = ", ".join(sorted(PIPELINES.keys()))
            msg = (
                f"Unknown pipeline '{pipeline_name}'. Available: {available}"
                if lang == "en"
                else f"Bilinmeyen pipeline '{pipeline_name}'. Mevcut senaryolar: {available}"
            )
            return {"error": msg, "available": list(PIPELINES.keys())}

        spec = PIPELINES[key]
        title = spec["title_en"] if lang == "en" else spec["title_tr"]
        desc = spec["description_en"] if lang == "en" else spec["description_tr"]
        rules = BEHAVIOR_RULES_EN if lang == "en" else BEHAVIOR_RULES
        brand_text, _ = get_brand_profile()

        sections = [
            rules,
            "---",
            f"# {'MULTI-AGENT PIPELINE' if lang == 'en' else 'ÇOKLU AJAN PIPELINE'}: {title}",
            desc,
        ]
        if brand_text:
            sections.append(
                f"\n## {'BRAND PROFILE' if lang == 'en' else 'MARKA PROFİLİ'}\n{brand_text}"
            )
        if gorev.strip():
            sections.append(
                f"\n## {'GLOBAL TASK CONTEXT' if lang == 'en' else 'ANA GÖREV BAĞLAMI'}\n{gorev.strip()}"
            )

        steps_meta = []
        for idx, (step_cmd, task_tr, task_en) in enumerate(spec["steps"], 1):
            canonical_cmd, slug, _ = self.resolve_command_full(step_cmd)
            step_task = task_en if lang == "en" else task_tr
            agent_name = COMMAND_TO_AGENT.get(canonical_cmd or "", "Müdür")
            agent_slug = COMMAND_TO_SLUG.get(canonical_cmd or "", "mudur")

            if log_action:
                log_agent_action(
                    agent_name,
                    step_cmd,
                    f"[{title} #{idx}] {gorev.strip() or step_task}",
                    status="started",
                )

            ref_slice = (
                self.load_agent_section(slug, canonical_cmd, lang=lang)
                if slug and canonical_cmd
                else ""
            )
            sections.append(
                f"\n---\n## {'STEP' if lang == 'en' else 'ADIM'} {idx}: {agent_name} (`{step_cmd}`)\n"
                f"**{'Objective' if lang == 'en' else 'Hedef'}:** {step_task}\n\n"
                f"{ref_slice}"
            )
            steps_meta.append(
                {
                    "step": idx,
                    "agent": agent_name,
                    "agent_slug": agent_slug,
                    "command": step_cmd,
                    "objective": step_task,
                }
            )

        footer = (
            "\n---\nExecute each step sequentially. Pass the output of step N as input into step N+1."
            if lang == "en"
            else "\n---\nHer adımı sırayla üret. N. adımın çıktısını N+1. adımın girdisi olarak kullan."
        )
        sections.append(footer)

        return {
            "pipeline": key,
            "title": title,
            "description": desc,
            "steps": steps_meta,
            "workflow": "\n".join(sections),
        }

    def get_pipelines_list(self, lang: str = "tr") -> list[dict[str, Any]]:
        """Return metadata for all built-in multi-agent pipelines."""
        result = []
        for key, spec in PIPELINES.items():
            result.append(
                {
                    "id": key,
                    "aliases": list(spec.get("aliases", ())),
                    "title": spec["title_en"] if lang == "en" else spec["title_tr"],
                    "description": spec["description_en"] if lang == "en" else spec["description_tr"],
                    "steps": [
                        {
                            "command": cmd,
                            "agent": COMMAND_TO_AGENT.get(cmd.split()[0], "Müdür"),
                            "objective": t_en if lang == "en" else t_tr,
                        }
                        for cmd, t_tr, t_en in spec["steps"]
                    ],
                }
            )
        return result

    def get_commands_list(self, lang: str = "tr") -> list[dict[str, Any]]:
        """Return all commands grouped by department slug, including aliases & custom agents."""
        by_slug: dict[str, list[str]] = {}
        for cmd, slug in COMMAND_MAP.items():
            by_slug.setdefault(slug, []).append(cmd)

        titles = REFERENCE_TITLES_EN if lang == "en" else REFERENCE_TITLES
        result: list[dict[str, Any]] = []
        for slug, title in titles.items():
            result.append(
                {
                    "slug": slug,
                    "title": title,
                    "commands": sorted(by_slug.get(slug, [])),
                }
            )

        custom_agents = list_custom_agents()
        if custom_agents:
            result.append(
                {
                    "slug": "custom",
                    "title": "Custom Agents (.ada-turbo/agents)" if lang == "en" else "Özel Ajanlar (.ada-turbo/agents)",
                    "commands": [c["command"] for c in custom_agents],
                }
            )
        return result

    def extract_context(self, task: str, command: str) -> dict[str, Any]:
        ctx: dict[str, Any] = {
            "product": "ADA Projesi",
            "industry": "SaaS",
            "keywords": [],
            "command": command.lower().strip() if command else "",
            "task": task.strip() if task else "",
            "variations": 3,
            "format": "standard",
        }
        if not task:
            return ctx

        task_lower = task.lower()
        parts = [p.strip() for p in task.split(",") if p.strip()]
        if parts:
            ctx["product"] = parts[0]

        industries = {
            "fintech": ["fintech", "finance", "finans", "para", "bank", "ödeme", "payment", "crypto", "kripto", "investment", "yatırım"],
            "healthtech": ["health", "healthtech", "sağlık", "medikal", "doctor", "hastane", "tıp"],
            "e-commerce": ["e-ticaret", "e-commerce", "market", "shop", "satış", "retail", "perakende", "store"],
            "hr-tech": ["hr", "human resources", "insan kaynakları", "onboarding", "recruit", "işe alım"],
            "ed-tech": ["edtech", "education", "eğitim", "okul", "öğrenci", "course", "ders"],
            "ai-tech": ["ai", "artificial intelligence", "yapay zeka", "llm", "gpt", "model", "makine öğrenmesi", "ml"],
            "b2b-saas": ["saas", "b2b", "crm", "dashboard", "b2b saas", "yazılım", "software"],
        }
        for ind, terms in industries.items():
            if any(t in task_lower for t in terms):
                ctx["industry"] = ind
                break

        var_match = re.search(r"(\d+)\s*(?:variation|varyasyon|adet|tane|kopya)", task_lower)
        if var_match:
            ctx["variations"] = max(1, min(10, int(var_match.group(1))))

        fmt_match = re.search(r"--format=(\S+)", ctx["command"])
        if fmt_match:
            ctx["format"] = fmt_match.group(1)
        return ctx

    def generate_agent_output(
        self,
        agent_slug: str,
        name: str,
        command: str,
        task: str,
        lang: str = "tr",
    ) -> str:
        """Generate an offline illustrative template output for any of the 26 agents."""
        if lang == "en":
            raw_en = self._generate_raw_output_en(agent_slug, name, command, task)
            banner_en = (
                "\n\n---\n> *[DEMO / OFFLINE TEMPLATE] This output contains illustrative template data. "
                "Use the Live AI engine or IDE MCP integration for real project deliverables.*"
            )
            return raw_en + banner_en
        raw_output = self._generate_raw_output(agent_slug, name, command, task)
        banner = (
            "\n\n---\n> *[DEMO / ÇEVRİMDIŞI ŞABLON] Bu çıktı illüstratif şablon verileri içerir. "
            "Gerçek proje çıktısı için Live AI motorunu veya IDE MCP entegrasyonunu kullanın.*"
        )
        return raw_output + banner

    def _generate_raw_output_en(self, agent_slug: str, name: str, command: str, task: str) -> str:
        """Native idiomatic English demo templates for all 26 agents (zero Turkish leaks)."""
        ctx = self.extract_context(task, command)
        cmd = ctx["command"]
        prod = ctx["product"] if ctx["product"] != "ADA Projesi" else "ADA Project"
        ind = ctx["industry"]
        num = ctx["variations"]
        d7, d10, d14, d21 = _due(7), _due(10), _due(14), _due(21)

        if agent_slug == "cfo":
            if "mrr" in cmd:
                new_mrr = random.randint(15, 60) * 1000
                exp_mrr = random.randint(5, 20) * 1000
                react_mrr = random.randint(1, 5) * 1000
                contraction_mrr = random.randint(2, 8) * 1000
                churn_mrr = random.randint(3, 12) * 1000
                start_mrr = random.randint(100, 500) * 1000
                net_change = new_mrr + exp_mrr + react_mrr - contraction_mrr - churn_mrr
                end_mrr = start_mrr + net_change
                nrr = ((start_mrr + exp_mrr - contraction_mrr - churn_mrr) / start_mrr) * 100
                grr = ((start_mrr - contraction_mrr - churn_mrr) / start_mrr) * 100
                return f"""# CFO MRR Movement & Revenue Analysis: {prod}

Status: 🟢 Healthy (Net Positive Growth)

## Monthly MRR Flow Table (Current Period)
- **Beginning MRR:** ${start_mrr:,}
- **(+) New Business MRR:** ${new_mrr:,}
- **(+) Expansion MRR:** ${exp_mrr:,}
- **(+) Reactivation MRR:** ${react_mrr:,}
- **(-) Contraction MRR:** -${contraction_mrr:,}
- **(-) Churn MRR:** -${churn_mrr:,}
- **Ending MRR:** ${end_mrr:,}

## Net Change & Growth Metrics
- **Net MRR Change:** ${net_change:+,} ({round((net_change / start_mrr) * 100, 2):+.2f}%)
- **Net Revenue Retention (NRR):** {round(nrr, 1)}%
- **Gross Revenue Retention (GRR):** {round(grr, 1)}%

## Action List
- [ ] Churn root-cause review | Owner: CS & CFO | Due: {d7}
- [ ] Pricing tier update approval | Owner: CEO & CFO | Due: {d14}"""

            if "birim" in cmd or "unit" in cmd:
                cac = random.randint(150, 450)
                arpu = random.randint(35, 120)
                gm = random.randint(72, 89)
                churn = round(random.uniform(1.2, 3.8), 2)
                ltv = int((arpu * (gm / 100)) / (churn / 100))
                return f"""# CFO Unit Economics Report: {prod}

Status: 🟢 Healthy SaaS Economics

- **CAC:** ${cac:,} | **ARPU:** ${arpu:,} | **Gross Margin:** {gm}%
- **Monthly Churn:** {churn}% | **LTV:** ${ltv:,}
- **LTV:CAC:** {round(ltv / cac, 2)}x | **Payback:** {round(cac / (arpu * (gm / 100)), 1)} months

## Action List
- [ ] Ad CAC optimization brief | Owner: Performance & CFO | Due: {d10}"""

            cash = random.randint(80, 450) * 10000
            burn = random.randint(30, 150) * 1000
            mrr = random.randint(15, 80) * 5000
            opex = mrr + burn
            runway = cash / burn if burn > 0 else float("inf")
            status = "🟢 Healthy" if runway >= 18 else "🟡 Start planning" if runway >= 12 else "🟠 Begin fundraising"
            return f"""# CFO Runway & Burn Rate Report: {prod}

Status: {status} (Runway: {runway:.1f} months)

## Financial Snapshot
- **Cash Balance:** ${cash:,}
- **Monthly Net Burn:** ${burn:,}
- **Monthly Revenue (MRR):** ${mrr:,}
- **Monthly Expenses (OpEx):** ${opex:,}

## Scenario Models
1. **Static:** {runway:.1f} months
2. **20% Cost Reduction:** Burn ${int(burn * 0.8):,}, Runway {cash / (burn * 0.8):.1f} months
3. **Aggressive Growth (+30% burn):** Burn ${int(burn * 1.3):,}, Runway {cash / (burn * 1.3):.1f} months
4. **Crisis (+50% burn):** Burn ${int(burn * 1.5):,}, Runway {cash / (burn * 1.5):.1f} months

## Action List
- [ ] Third-party vendor audit | Owner: CFO & CTO | Due: {d10}
- [ ] Fundraising data room prep | Owner: CEO & CFO | Due: {d21}"""

        if agent_slug == "copywriter":
            pools = {
                "fintech": [
                    ("Clarity for Every Dollar.", "Fast, transparent financial control for growing teams."),
                    ("Smart Investing, Zero Friction.", "Data-backed portfolio tracking in one place."),
                    ("Finance Built for Founders.", "Track spend in real time and focus on growth."),
                ],
                "ai-tech": [
                    ("Automate the Busywork.", "Turn repetitive workflows into reliable results."),
                    ("Let Your Data Speak.", "Transform raw metrics into clear executive briefs."),
                    ("Ship Faster, Stress Less.", "Keep your team focused on high-leverage work."),
                ],
                "e-commerce": [
                    ("Scale Commerce Effortlessly.", "Inventory, shipping, and orders unified in one hub."),
                    ("Sell Globally From Day One.", "Local payments and automated fulfillment built in."),
                    ("Turn Visitors Into Loyal Buyers.", "Smarter campaigns and personalized product flows."),
                ],
            }
            default_pool = [
                ("End Team Chaos Today.", "Tasks, docs, and decisions synced in one workspace."),
                ("Built for Growing Teams.", "Standardize operations and eliminate missed deadlines."),
                ("Turn Leads Into Revenue.", "Launch your CRM pipeline in minutes and track every deal."),
            ]
            selected = random.sample(pools.get(ind, default_pool), min(max(3, num), 3))
            items_md = "".join(
                f"### Variation {i + 1}: {tag}\n- **Rationale:** {desc}\n- **Audience:** {ind.title()} decision makers\n\n"
                for i, (tag, desc) in enumerate(selected)
            )
            return f"""# Copywriter Output: Tagline & Copy Variations ({prod})

Target Product: **{prod}**
Tone: **Clear, Direct, Trustworthy**

{items_md}## Action List
- [ ] Test top 3 variations with target audience | Owner: Strategy & Copywriter | Due: {d7}
- [ ] Preliminary domain/handle check | Owner: Brand Strategist | Due: {d10}"""

        en_templates: dict[str, str] = {
            "strateji-direktoru": f"""# Creative Brief: {prod}

Prepared by: **Strategy Director**
Client / Product: **{prod}** ({ind.upper()})

## 1. Why We Are Here
Clarify the core value proposition of {prod} and drive measurable growth.

## 2. Who We Are Talking To
Founders, product leaders, and operations teams in {ind.title()}.

## 3. Single Message (What)
"**Simplify your workflow with {prod} and focus on what matters.**"

## 4. Desired Feeling
Clear, Trustworthy, Agile.

## Action List
- [ ] Copywriter headline sprint | Owner: Strategy & Copywriter | Due: {d7}
- [ ] Key visual brief handoff | Owner: Strategy & Art Director | Due: {d10}""",
            "marka-stratejisti": f"""# Brand Positioning Report: {prod}

Industry: **{ind.title()}**
Status: 🟢 Draft Ready

## 4-Dimension Positioning Statement
"For {ind.title()} teams tired of fragmented tools, {prod} is the focused workspace that brings every workflow together."

## Action List
- [ ] Tone-of-voice guide approval | Owner: Brand Strategist | Due: {d10}""",
            "yaratici-direktor": f"""# Creative Concept Directions: {prod}

Status: 🟢 Round 1 Review

- **Variation 1:** "Cut Through the Noise"
- **Variation 2:** "From Idea to Delivery in One Flow"
- **Variation 3:** "The Power of Focused Teams"

## Action List
- [ ] Round 1 QC and presentation deck | Owner: Creative Director | Due: {d7}""",
            "art-director": f"""# Art Director Design System & Key Visual Guide: {prod}

Status: 🟢 Draft Ready

## Color Palette
- **Primary:** `#6c5ce7`
- **Background:** `#0e1018`
- **Accent:** `#34d399`

## Directions
- **Variation 1:** Retro dark terminal aesthetic
- **Variation 2:** Minimalist editorial grid
- **Variation 3:** High-contrast typography focus

## Action List
- [ ] Figma component library setup | Owner: Art Director | Due: {d10}""",
            "yapimci": f"""# Producer Commercial Budget Plan: {prod}

Status: 🟡 Proposal Stage

| Phase | Estimate |
|-------|----------|
| Pre-Production | ${random.randint(8, 18) * 1000:,} |
| Production | ${random.randint(25, 50) * 1000:,} |
| Post-Production | ${random.randint(10, 22) * 1000:,} |

## Action List
- [ ] Casting and location shortlist | Owner: Producer & Creative | Due: {d7}""",
            "performans-pazarlama": f"""# Performance Marketing Report: {prod}

Status: 🟢 Active Optimization

- **Impressions:** {random.randint(80, 250) * 1000:,}
- **Clicks:** {random.randint(2000, 6500):,}
- **ROAS:** {round(random.uniform(2.8, 5.2), 1)}x

## Action List
- [ ] Negative keyword cleanup | Owner: Performance Marketing | Due: {d7}""",
            "seo": f"""# SEO Core Web Vitals Report: {prod}

Status: 🟢 Healthy Baseline (Health: {random.randint(84, 98)}/100)

- **LCP:** {round(random.uniform(1.4, 2.4), 2)}s
- **CLS:** {round(random.uniform(0.01, 0.08), 3)}
- **INP:** {random.randint(75, 190)}ms

## Action List
- [ ] Convert hero assets to WebP | Owner: Art Director & Frontend | Due: {d7}
- [ ] Validate robots.txt and sitemap.xml | Owner: SEO | Due: {d10}""",
            "e-posta-crm": f"""# Email / CRM Welcome Automation Sequence: {prod}

Status: 🟢 Draft Ready

- **Email 1 (T+0):** "Welcome to {prod}"
- **Email 2 (T+2 days):** "Set up your first workflow in 3 minutes"
- **Email 3 (T+5 days):** "Customer playbook and quick wins"

## Action List
- [ ] Import HTML templates into ESP | Owner: Email & CRM | Due: {d10}""",
            "growth-hacker": f"""# Growth Hacker Experiment & A/B Test Plan: {prod}

Status: 🟢 ICE Prioritization Complete

| Experiment | Impact | Confidence | Ease | ICE |
|------------|--------|------------|------|-----|
| Simplify signup form | 8 | 9 | 9 | **648** |
| Default annual billing toggle | 9 | 8 | 9 | **648** |
| Add social proof strip | 7 | 7 | 8 | **392** |

## Action List
- [ ] Ship top 2 experiments | Owner: Growth & Engineering | Due: {d7}""",
            "sosyal-medya": f"""# Social Media Content Calendar: {prod}

Status: 🟢 Weekly Draft Ready

- **Monday (LinkedIn):** Industry insight and pain-point breakdown
- **Wednesday (X):** Step-by-step product walkthrough thread
- **Friday (Instagram):** Short demo Reel

## Action List
- [ ] Visual and copy sign-off | Owner: Social Media | Due: {d7}""",
            "icerik-stratejisti": f"""# Content Atomization & SEO Strategy Plan: {prod}

Status: 🟢 Editorial Plan Ready

1. **Cornerstone Guide:** 2,000-word authoritative article
2. **LinkedIn Series:** 3 short derivative posts
3. **Newsletter:** Weekly digest summary

## Action List
- [ ] Approve editorial calendar | Owner: Content Strategist | Due: {d10}""",
            "influencer": f"""# Influencer Vetting & Budget Plan: {prod}

Status: 🟡 Candidate Review

- **Tier 1 (Niche Experts):** High-trust domain voices with strong engagement
- **Tier 2 (Micro Creators):** Conversion-oriented short-form video partners

## Action List
- [ ] Send briefs and gather quotes | Owner: Influencer Lead | Due: {d10}""",
            "medya-planlama": f"""# Media Planning Budget & Channel Mix: {prod}

Total Budget: **$150,000**
Status: 🟢 Allocation Draft Ready

- **Digital Paid (LinkedIn & Google):** 60% ($90,000)
- **Niche Newsletters & Sponsorships:** 25% ($37,500)
- **Retargeting:** 15% ($22,500)

## Action List
- [ ] Ad account budget approval | Owner: Media Planner | Due: {d7}""",
            "hesap-yoneticisi": f"""# Client Brief Intake Record: {prod}

Prepared by: **Account Manager**

## 5 Mandatory Questions
1. Business goal: {{X}}
2. Budget: ${{Y}}
3. Timeline: {{Z}} weeks
4. Success metric: {{KPI}}
5. Decision maker: {{Owner}}

## Action List
- [ ] Internal kickoff meeting | Owner: Account Manager | Due: {d7}""",
            "proje-yoneticisi": f"""# Project Management Plan & Roadmap: {prod}

Project Owner: **Project Manager**
Status: 🟢 On Track

- **Phase 1:** Strategy & brief (Completed)
- **Phase 2:** Design & prototype (In Progress)
- **Phase 3:** Build & QA (Pending)

## Action List
- [ ] Weekly risk and milestone report | Owner: Project Manager | Due: {d7}""",
            "musteri-basarisi": f"""# Customer Success Health Score Report: {prod}

Status: 🟢 Healthy (Green Track)

- **NPS:** {{X}}/10
- **First Response Time (FRT):** {{X}} min
- **Average Resolution Time:** {{X}} hours

## Action List
- [ ] Update FAQ and onboarding guide | Owner: Customer Success | Due: {d7}""",
            "kriz-iletisimi": f"""# Crisis Communications Action Plan: {prod}

Status: 🔴 Simulated Alert

## Holding Statement
"We are investigating an issue affecting {prod}. We will share regular updates until full resolution."

## Action List
- [ ] Technical post-mortem and PR sync | Owner: Crisis Comms & CTO | Due: {d7}""",
            "pr": f"""# PR Press Release: {prod}

Status: 🟢 Draft Ready

## Summary (5W)
**{prod}** announced its latest platform release on {datetime.now().strftime('%Y-%m-%d')} to help teams coordinate faster.

## Action List
- [ ] Media list and spokesperson briefing | Owner: PR | Due: {d7}""",
            "analitik": f"""# Analytics Data Report: {prod}

Status: 🟢 Data Taxonomy Ready

## 3-Tier KPI Summary
- **Tier 1 (North Star):** MAU: {{X}} / Target: {{Y}}
- **Tier 2 (Health):** Activation: {{X}}% | Churn: {{Y}}%
- **Tier 3 (Operational):** LinkedIn CTR: {{X}}%

## Action List
- [ ] Validate funnel tracking events | Owner: Analytics & CTO | Due: {d7}""",
            "ceo-urun": f"""# CEO & Product Roadmap: {prod}

Status: 🟢 Prioritization Complete

| Feature | Reach | Impact | Confidence | Effort | RICE |
|---------|-------|--------|------------|--------|------|
| Automated Reporting | 800 | 3.0 | 80% | 3 | **640** |
| Fast Onboarding | 1000 | 1.5 | 90% | 1 | **1350** |

## Action List
- [ ] Sprint 1 planning | Owner: CEO / Product & CTO | Due: {d7}""",
            "cto": f"""# CTO Architecture Decision Record (ADR): {prod}

Status: 🟢 Accepted (Type 2 Decision - Reversible)

## Context & Decision
Introduce a scalable caching and read-replica layer to handle rising traffic for {prod}.

## Action List
- [ ] Provision staging cluster | Owner: CTO & DevOps | Due: {d10}""",
            "kurmay-baskani": f"""# Chief of Staff OKR Sync & Alignment Report: {prod}

Status: 🟢 Aligned

## Summary
- Resolved cross-department budget and priority trade-offs around quarterly OKRs.

## Action List
- [ ] Update OKR tracking sheet | Owner: Chief of Staff | Due: {d7}""",
            "istihbarat": f"""# Intelligence Competitor Analysis & Market Map: {prod}

Industry: **{ind.title()}**

## SWOT Summary
- **Strengths:** Clean UX and modular automation
- **Weaknesses:** Early brand awareness
- **Opportunities:** Tool fatigue across teams
- **Threats:** Bundled incumbent suites

## Action List
- [ ] Track competitor pricing and releases | Owner: Intelligence | Due: {d14}""",
            "mudur": f"""# Agency Weekly Report & Manager Summary: {prod}

Status: 🟢 Nominal Operations

## Overview
- All department workflows are active and synchronized.
- No critical blockers reported.

## Action List
- [ ] Weekly agency sync meeting | Owner: Manager | Due: {d7}""",
        }

        if agent_slug in en_templates:
            return en_templates[agent_slug]

        clean_cmd = command if command else "/manager"
        clean_task = task if task else "Department task"
        return f"""# {agent_slug.replace('-', ' ').title()} Report: {prod}

Active Command: `{clean_cmd}`

## Task
**"{clean_task}"** prepared following ADA Turbo standards.

## Action List
- [ ] Final review and approval | Owner: {agent_slug.replace('-', ' ').title()} | Due: {d10}"""

    def _generate_raw_output(self, agent_slug: str, name: str, command: str, task: str) -> str:
        ctx = self.extract_context(task, command)
        cmd = ctx["command"]
        prod = ctx["product"]
        ind = ctx["industry"]
        num = ctx["variations"]
        d7, d10, d14, d21 = _due(7), _due(10), _due(14), _due(21)

        if agent_slug == "cfo":
            if "mrr" in cmd:
                new_mrr = random.randint(15, 60) * 1000
                exp_mrr = random.randint(5, 20) * 1000
                react_mrr = random.randint(1, 5) * 1000
                contraction_mrr = random.randint(2, 8) * 1000
                churn_mrr = random.randint(3, 12) * 1000
                start_mrr = random.randint(100, 500) * 1000
                net_change = new_mrr + exp_mrr + react_mrr - contraction_mrr - churn_mrr
                end_mrr = start_mrr + net_change
                nrr = ((start_mrr + exp_mrr - contraction_mrr - churn_mrr) / start_mrr) * 100
                grr = ((start_mrr - contraction_mrr - churn_mrr) / start_mrr) * 100
                return f"""# CFO MRR Hareketi ve Gelir Analizi: {prod}

Durum: 🟢 Sağlıklı (Net Pozitif Büyüme)

## Aylık MRR Akış Tablosu (Mevcut Dönem)
- **Başlangıç MRR (Beginning MRR):** ₺{start_mrr:,}
- **(+) Yeni Satış MRR (New Business):** ₺{new_mrr:,}
- **(+) Genişleme MRR (Expansion):** ₺{exp_mrr:,}
- **(+) Yeniden Aktivasyon MRR (Reactivation):** ₺{react_mrr:,}
- **(-) Daralma MRR (Contraction):** -₺{contraction_mrr:,}
- **(-) Churn MRR (İptal):** -₺{churn_mrr:,}
- **Bitiş MRR (Ending MRR):** ₺{end_mrr:,}

## Net Değişim & Büyüme Metrikleri
- **Net MRR Değişimi:** ₺{net_change:+,} (%{round((net_change / start_mrr) * 100, 2):+,})
- **Net Gelir Elde Tutma (NRR):** %{round(nrr, 1)}
- **Brüt Gelir Elde Tutma (GRR):** %{round(grr, 1)}

## Aksiyon Listesi
- [ ] Churn analiz toplantısı | Sahip: CS & CFO | Term: {d7}
- [ ] Fiyat güncelleme onayı | Sahip: CEO & CFO | Term: {d14}"""

            if "birim" in cmd or "ekonomi" in cmd:
                cac = random.randint(150, 450)
                arpu = random.randint(35, 120)
                gross_margin = random.randint(72, 89)
                churn_rate = round(random.uniform(1.2, 3.8), 2)
                ltv = int((arpu * (gross_margin / 100)) / (churn_rate / 100))
                ltv_cac = round(ltv / cac, 2)
                payback = round(cac / (arpu * (gross_margin / 100)), 1)
                return f"""# CFO Birim Ekonomi Analiz Raporu: {prod}

Durum: 🟢 Mükemmel SaaS Metrikleri (LTV:CAC > 3x)

## Birim Ekonomi Metrikleri
- **Ortalama Müşteri Edinme Maliyeti (CAC):** ₺{cac:,}
- **Ortalama Kullanıcı Başına Gelir (ARPU):** ₺{arpu:,}
- **Brüt Kar Marjı (Gross Margin):** %{gross_margin}
- **Aylık Müşteri Kayıp Oranı (Churn):** %{churn_rate}
- **Müşteri Ömür Boyu Değeri (LTV):** ₺{ltv:,}

## Verimlilik Analizi
- **LTV:CAC Oranı:** {ltv_cac}x (🟢 Sağlıklı)
- **CAC Geri Ödeme Süresi (Payback Period):** {payback} ay (🟢 Hızlı)

## Aksiyon Listesi
- [ ] Reklam CAC optimizasyonu briefi | Sahip: Performans & CFO | Term: {d10}
- [ ] Yıllık plan indirim kampanyası | Sahip: Growth & CFO | Term: {d14}"""

            if "fiyat" in cmd:
                return f"""# CFO Fiyatlandırma ve Paket Analizi: {prod}

Paket Yapısı: Tier-based (Starter / Pro / Enterprise)

## Paket Önerileri ve Karşılaştırma
- **Starter Planı:** ₺290/ay (Mevcut conversion: %4.2, Churn: %5.1) -> Öneri: Fiyatı ₺390/ay yapıp limitleri daraltmak.
- **Pro Planı (En Popüler):** ₺890/ay (Mevcut conversion: %2.8, Churn: %1.8) -> Öneri: Yıllık ödemede %20 indirim sunmak.
- **Enterprise Planı:** ₺4,500+/ay (Mevcut conversion: %0.4) -> Öneri: Setup fee eklemek ve SLA taahhüdü vermek.

## Aksiyon Listesi
- [ ] Fiyatlandırma sayfasının A/B test planı | Sahip: Product & SEO | Term: {d10}"""

            if "p-and-l" in cmd or "profit" in cmd or "gelir-gider" in cmd:
                rev = random.randint(200, 800) * 1000
                cogs = int(rev * random.uniform(0.12, 0.22))
                gp = rev - cogs
                opex = int(gp * random.uniform(0.55, 0.78))
                ebitda = gp - opex
                return f"""# CFO Gelir ve Gider Tablosu (P&L): {prod}

Dönem: Q{((datetime.now().month - 1) // 3) + 1} Tahmini Raporlama

## Gelir / Gider Özeti
- **Toplam Brüt Gelir (Revenue):** ₺{rev:,}
- **Satılan Malın Maliyeti (COGS):** ₺{cogs:,}
- **Brüt Kar (Gross Profit):** ₺{gp:,} (Marj: %{round((gp / rev) * 100, 1)})
- **Operasyonel Giderler (OpEx):** ₺{opex:,}
- **EBITDA:** ₺{ebitda:,} (Marj: %{round((ebitda / rev) * 100, 1)})

## Aksiyon Listesi
- [ ] Bulut maliyetlerinin optimizasyonu | Sahip: CTO & CFO | Term: {d7}"""

            cash = random.randint(80, 450) * 10000
            burn = random.randint(30, 150) * 1000
            mrr = random.randint(15, 80) * 5000
            opex = mrr + burn
            runway_months = cash / burn if burn > 0 else float("inf")
            runway_str = f"{runway_months:.1f} ay" if burn > 0 else "Sonsuz"
            status_dot = (
                "🟢 Sağlıklı"
                if runway_months >= 18
                else "🟡 Plan yapmaya başla"
                if runway_months >= 12
                else "🟠 Yatırım turu başlat"
                if runway_months >= 6
                else "🔴 Kapatma kararı zamanı"
            )
            return f"""# CFO Runway & Burn Rate Raporu: {prod}

Durum: {status_dot} (Runway: {runway_str})

## Finansal Metrikler (Mevcut Durum)
- **Mevcut Kasa (Cash Balance):** ₺{cash:,}
- **Aylık Net Burn Rate (Net Zarar):** ₺{burn:,}
- **Aylık Gelir (MRR):** ₺{mrr:,}
- **Aylık Gider (OpEx):** ₺{opex:,}

## Senaryo Modelleri
1. **Statik (Mevcut Hız):** Runway {runway_str}
2. **%20 Tasarruf Modeli:** Net burn ₺{int(burn * 0.8):,}, Runway {cash / (burn * 0.8):.1f} ay
3. **Agresif Büyüme Modeli:** Net burn ₺{int(burn * 1.3):,}, Runway {cash / (burn * 1.3):.1f} ay
4. **Kriz Senaryosu:** Net burn ₺{int(burn * 1.5):,}, Runway {cash / (burn * 1.5):.1f} ay

## Aksiyon Listesi
- [ ] 3rd party vendor giderlerinin denetimi | Sahip: CFO & CTO | Term: {d10}
- [ ] Seri A yatırım turu hazırlık dosyası | Sahip: CEO & CFO | Term: {d21}"""

        if agent_slug == "copywriter":
            pools = {
                "fintech": [
                    ("Finansal Özgürlüğün Yeni Pusulası.", "Paranızın kontrolü tamamen sizde. Hızlı, şeffaf, güvenli."),
                    ("Akıllı Yatırım, Sıfır Karmaşa.", "Veri odaklı portföy yönetimi cebinizde."),
                    ("Girişimler İçin Akıllı Bütçe Yönetimi.", "Giderlerinizi anlık izleyin, büyümeye odaklanın."),
                    ("Tek API ile Tüm Finans Akışı.", "Bankacılık ve ödeme süreçlerinizi dakikalarda bağlayın."),
                    ("Komisyonsuz, Hızlı ve Küresel Ödemeler.", "Sınırları aşın, nakit akışınızı özgürleştirin."),
                ],
                "healthtech": [
                    ("Sağlığınız İçin Dijital Yol Arkadaşınız.", "Randevular, tahliller ve doktorunuz tek ekranda."),
                    ("Sağlıklı Yaşama Bilimsel Yaklaşım.", "Kişiselleştirilmiş beslenme ve antrenman planları."),
                    ("Zihinsel Sağlığınız İçin Güvenli Liman.", "Online terapi ve meditasyon seansları cebinizde."),
                ],
                "ai-tech": [
                    ("İşinizi Otomatize Edin, Zaman Kazanın.", "Tekrarlayan süreçleri saniyeler içinde tamamlayın."),
                    ("Verileriniz Konuşsun.", "Ham veriyi dakikalar içinde eyleme dönük raporlara çevirin."),
                    ("Daha Hızlı Üretim, Daha Az Karmaşa.", "Ekibinizin odaklandığı işi gerçek anlamda büyütün."),
                ],
                "e-commerce": [
                    ("E-Ticarette Başarıyı Otomatize Edin.", "Stok, kargo ve sipariş yönetimi tek platformda."),
                    ("Küresel Pazarlara Açılmanın En Kolay Yolu.", "Yerel ödeme yöntemleri ve gümrük entegrasyonu dahil."),
                    ("Ziyaretçileri Sadık Müşterilere Dönüştürün.", "Kişiselleştirilmiş öneri ve akıllı kampanya yönetimi."),
                ],
            }
            default_pool = [
                ("Takım Çalışmasında Karmaşaya Son.", "Görevler, dökümanlar ve iletişim tek merkezde."),
                ("Büyüyen Ekipler İçin Süreç Yönetimi.", "Operasyonunuzu standardize edin, hata oranını düşürün."),
                ("Müşteri Adaylarınızı Gelire Dönüştürün.", "CRM platformunuzu dakikalarda kurun, satışları takip edin."),
            ]
            slogans_pool = pools.get(ind, default_pool)
            count = min(max(3, num), len(slogans_pool))
            selected = random.sample(slogans_pool, count)

            if "tagline" in cmd:
                items_md = "".join(
                    f"### Varyasyon {i + 1}: {tag}\n- **Açıklama:** {desc}\n- **Hedef Kitle:** {ind.title()} ekipleri ve karar vericiler\n- **Ton:** Profesyonel, Güven Verici, Net\n\n"
                    for i, (tag, desc) in enumerate(selected)
                )
                return f"""# Copywriter Çıktısı: Tagline Varyasyonları ({prod})

Hedef Ürün: **{prod}**
Marka Tonu: **Güven Verici & Net**
İstenen Varyasyon Sayısı: **{count}**

{items_md}## Aksiyon Listesi
- [ ] Top 3 varyasyonun hedef kitle testine alınması | Sahip: Strateji & Copywriter | Term: {d7}
- [ ] Domain/handle ön kontrolü | Sahip: Marka Stratejisti | Term: {d10}"""

            if "headline" in cmd:
                return f"""# Copywriter Çıktısı: Headline A/B Test Havuzu ({prod})

Hedef Ürün: **{prod}** (Sektör: {ind.title()})

## A/B Test Headline Seçenekleri
- **Varyasyon 1 (Değer Önerisi):** "{selected[0][0]}"
- **Varyasyon 2 (Zaman Tasarrufu):** "Tüm süreçlerinizi tek ekranda toplayın ve zaman kazanın."
- **Varyasyon 3 (Kayıp Odaklı):** "Manuel iş takibinde her ay kaç saat kaybediyorsunuz?"

## Aksiyon Listesi
- [ ] Top 3 seçeneğin arama reklamı A/B testine alınması | Sahip: Performans Pazarlama | Term: {d7}"""

            if "body" in cmd:
                return f"""# Copywriter Çıktısı: Landing Page Body Copy ({prod})

İçerik Formülü: **PAS (Problem - Agitation - Solution)**

### 1. Problem
Ekipler işleri takip etmek için çok sayıda dağınık araç kullanıyor; teslim tarihleri ve bağlam kayboluyor.

### 2. Agitation
Kimin ne yaptığını bilmemek mikro-yönetimi artırıyor ve durum toplantılarını uzatıyor.

### 3. Solution
**{prod}**, görev yönetimi, iletişim ve raporlamayı tek çalışma alanında birleştirir.

## CTA Alternatifleri
- *Varyasyon 1:* "Ücretsiz Denemeyi Başlatın"
- *Varyasyon 2:* "5 Dakikada Ekibinizi Kurun"
- *Varyasyon 3:* "Canlı Demoyu İnceleyin" """

            if "script" in cmd:
                return f"""# Copywriter Çıktısı: 30 Saniyelik Reklam Scripti ({prod})

Format: **Reels / TikTok (9:16) Video Scripti**

| Süre | Görüntü | Ses | Alt Yazı |
|------|---------|-----|----------|
| 00-05s | Dağınık masa ve bildirim yağmuru | "E-postalar arasında kaybolmaktan yoruldunuz mu?" | Karmaşaya son! |
| 05-15s | {prod} ekranında tek tıkla planlama | "{prod} ile tüm projelerinizi tek ekranda yönetin." | {prod} ile tanışın |
| 15-30s | Logo + CTA kartı | "Hemen ücretsiz deneyin." | Link profilde |"""

            return f"""# Copywriter Çıktısı: LinkedIn Lansman Postu ({prod})

## Varyasyon 1 (Doğrudan)
Dağınık araçlar ve bitmeyen durum toplantıları ekiplerin odağını dağıtıyor. **{prod}** tüm süreçleri tek merkezde toplar.

## Varyasyon 2 (Soru Açılışı)
Ekibiniz haftada kaç saatini "iş hakkında konuşmaya" harcıyor? **{prod}** ile tanışın.

## Varyasyon 3 (Liste Formatı)
- Tek merkezden proje takibi
- Otomatik durum raporlaması
- Daha net teslim tarihleri

## Aksiyon Listesi
- [ ] Görsel eşleştirme ve yayın planı | Sahip: Sosyal Medya & Copywriter | Term: {d7}"""

        if agent_slug == "strateji-direktoru":
            if "konsept" in cmd:
                return f"""# Yaratıcı Konsept Yönleri: {prod}

Durum: 🟡 Değerlendirme Aşamasında

### Yön 1: "Sessiz Verimlilik"
- **Ana Fikir:** Bildirim gürültüsü olmadan çalışan akıllı çalışma alanı.

### Yön 2: "Ofis Düzeni"
- **Ana Fikir:** Karmaşık kurumsal araçlara karşı yalın alternatif.

### Yön 3: "Hız ve Netlik"
- **Ana Fikir:** Fikirden teslimata en kısa yol.

## Aksiyon Listesi
- [ ] Konsept sunumu toplantısı | Sahip: Strateji & Hesap | Term: {d7}"""

            return f"""# Yaratıcı Brief: {prod}

Hazırlayan: **Strateji Direktörü**
Müşteri / Ürün: **{prod}** ({ind.upper()})

## 1. Niye Buradayız (Why)
{prod} markasının temel değer önerisini netleştirmek ve ölçülebilir büyüme sağlamak.

## 2. Kime Konuşuyoruz (Who)
{ind.title()} sektöründeki ürün liderleri, kurucular ve operasyon ekipleri.

## 3. Ne Diyoruz (What)
"**{prod} ile iş akışınızı sadeleştirin, ekibinize odaklanın.**"

## 4. Hangi Hisle (How feel)
Net, Güven Verici, Çevik.

## Aksiyon Listesi
- [ ] Copywriter headline seansı | Sahip: Strateji & Copywriter | Term: {d7}
- [ ] Key visual brief iletimi | Sahip: Strateji & Art Director | Term: {d10}"""

        if agent_slug == "cto":
            tech_stack = "PostgreSQL & Redis"
            if "postgres" in task.lower() or "db" in task.lower():
                tech_stack = "PostgreSQL Read Replica"
            elif "redis" in task.lower() or "cache" in task.lower():
                tech_stack = "Redis Cluster Cache"
            elif "aws" in task.lower() or "lambda" in task.lower():
                tech_stack = "AWS Lambda Serverless"
            elif "graphql" in task.lower():
                tech_stack = "GraphQL Gateway"
            debt_score = random.randint(12, 28)
            return f"""# CTO Mimari Karar Belgesi (ADR): {prod}

Durum: 🟢 Kabul Edildi (Type 2 Karar - Geri Dönülebilir)
Teknoloji Seçimi: **{tech_stack}**

## 1. Bağlam ve Sorun Tanımı
{prod} uygulamasının artan yükü nedeniyle ölçeklenebilirlik darboğazları gözlemleniyor.

## 2. Karar
Mimariye **{tech_stack}** katmanının eklenmesine karar verilmiştir.

## 3. Teknik Borç Envanteri
- **Eski modül refaktörü:** Skor {debt_score} (Bu çeyrek)
- **Entegrasyon testleri:** Skor 8 (Backlog)

## Aksiyon Listesi
- [ ] Staging cluster kurulumu | Sahip: CTO & DevOps | Term: {d10}"""

        if agent_slug == "seo":
            lcp = round(random.uniform(1.6, 3.2), 2)
            cls = round(random.uniform(0.01, 0.2), 3)
            health = random.randint(82, 98)
            return f"""# SEO Core Web Vitals Raporu: {prod}

Durum: {'🔴 İyileştirme Gerekli' if lcp > 2.5 or cls > 0.1 else '🟢 İyi'} (Health: {health}/100)

## Core Web Vitals
- **LCP:** {lcp}s
- **CLS:** {cls}
- **INP:** {random.randint(80, 220)}ms

## Aksiyon Listesi
- [ ] Hero görsellerinin WebP dönüşümü | Sahip: Art Director & Frontend | Term: {d7}
- [ ] robots.txt ve sitemap.xml doğrulaması | Sahip: SEO | Term: {d10}"""

        if agent_slug == "art-director":
            return f"""# Art Director Tasarım Sistemi & Key Visual Rehberi: {prod}

Durum: 🟢 Taslak Hazır

## Renk Paleti
- **Primary:** `#6c5ce7`
- **Background:** `#0e1018`
- **Accent:** `#34d399`

## Yön Seçenekleri
- **Varyasyon 1:** Koyu retro terminal estetiği
- **Varyasyon 2:** Minimalist editöryal grid
- **Varyasyon 3:** Yüksek kontrastlı tipografi odaklı

## Aksiyon Listesi
- [ ] Figma bileşen kütüphanesi | Sahip: Art Director | Term: {d10}"""

        if agent_slug == "yapimci":
            pre_prod = random.randint(15, 35) * 1000
            prod_cost = random.randint(45, 90) * 1000
            post_prod = random.randint(20, 45) * 1000
            total = pre_prod + prod_cost + post_prod
            return f"""# Yapımcı Reklam Prodüksiyon Bütçe Planı: {prod}

Durum: 🟡 Teklif Aşamasında

| Aşama | Maliyet |
|-------|---------|
| Pre-Prodüksiyon | ₺{pre_prod:,} |
| Prodüksiyon | ₺{prod_cost:,} |
| Post-Prodüksiyon | ₺{post_prod:,} |
| **TOPLAM** | **₺{total:,}** |

## Aksiyon Listesi
- [ ] Kast ve mekan alternatifleri | Sahip: Yapımcı & Kreatif | Term: {d7}"""

        if agent_slug == "performans-pazarlama":
            impressions = random.randint(80, 250) * 1000
            clicks = int(impressions * random.uniform(0.015, 0.038))
            conversions = int(clicks * random.uniform(0.05, 0.12))
            spend = random.randint(15, 45) * 1000
            cpc = round(spend / max(clicks, 1), 2)
            cpa = round(spend / max(conversions, 1), 2)
            roas = round(random.uniform(2.8, 5.2), 1)
            return f"""# Performans Pazarlama Raporu: {prod}

Durum: 🟢 Aktif ve Optimize Ediliyor

- **Gösterim:** {impressions:,}
- **Tıklama:** {clicks:,} (CTR: %{round((clicks / impressions) * 100, 2)})
- **Dönüşüm:** {conversions:,}
- **Bütçe:** ₺{spend:,}
- **CPC:** ₺{cpc} | **CPA:** ₺{cpa} | **ROAS:** {roas}x

## Aksiyon Listesi
- [ ] Negatif anahtar kelime temizliği | Sahip: Performans Pazarlama | Term: {d7}"""

        if agent_slug == "medya-planlama":
            return f"""# Medya Planlama Bütçe & Kanal Dağılımı: {prod}

Toplam Bütçe: **₺150,000**
Durum: 🟢 Dağılım Taslağı Hazır

## Kanal Dağılımı
- **Digital Paid (LinkedIn & Google):** %60 (₺90,000)
- **Niş Bültenler & Sponsorluk:** %25 (₺37,500)
- **Retargeting:** %15 (₺22,500)

## Aksiyon Listesi
- [ ] Reklam hesabı bütçe onayı | Sahip: Medya Planlama | Term: {d7}"""

        # Remaining specialized agents (all produce structured headings + action items)
        generic_templates: dict[str, str] = {
            "e-posta-crm": f"""# E-posta / CRM Hoş Geldin Otomasyon Serisi: {prod}

Durum: 🟢 Taslak Hazır

## Akış
- **Mail 1 (T+0):** "{prod} dünyasına hoş geldiniz!"
- **Mail 2 (T+2 gün):** "İlk iş akışınızı 3 dakikada kurun"
- **Mail 3 (T+5 gün):** "Örnek başarı hikayeleri"

## Aksiyon Listesi
- [ ] Şablonların ESP sistemine aktarımı | Sahip: E-posta / CRM | Term: {d10}""",
            "proje-yoneticisi": f"""# Proje Yönetim Planı & Yol Haritası: {prod}

Proje Sahibi: **Proje Yöneticisi**
Durum: 🟢 Zamanında İlerliyor

- **Faz 1:** Strateji & brief (🟢 Tamamlandı)
- **Faz 2:** Tasarım & prototip (🚧 Devam Ediyor)
- **Faz 3:** Geliştirme & QA (⏳ Beklemede)

## Aksiyon Listesi
- [ ] Haftalık risk ve milestone raporu | Sahip: Proje Yöneticisi | Term: {d7}""",
            "pr": f"""# PR Basın Bülteni: {prod}

Durum: 🟢 Basın Açıklaması Taslağı

## Özet (5W)
**{prod}**, ekiplerin koordinasyonunu hızlandıran yeni platformunu {datetime.now().strftime('%d.%m.%Y')} tarihinde duyurdu.

## Aksiyon Listesi
- [ ] Medya listesi ve sözcü brifingi | Sahip: PR | Term: {d7}""",
            "analitik": f"""# Analitik Veri Raporu: {prod}

Durum: 🟢 Veri Taksonomisi Hazır

## 3-Tier KPI Özeti
- **Tier 1 (North Star):** MAU: {{X}} / Hedef: {{Y}}
- **Tier 2 (İş Sağlığı):** Aktivasyon: %{{X}} | Churn: %{{Y}}
- **Tier 3 (Operasyonel):** LinkedIn CTR: %{{X}}

## Aksiyon Listesi
- [ ] Dönüşüm hunisi event doğrulaması | Sahip: Analitik & CTO | Term: {d7}""",
            "musteri-basarisi": f"""# Müşteri Başarısı (CS) Sağlık Skoru Raporu: {prod}

Durum: 🟢 Sağlıklı (Yeşil Hat)

- **NPS:** {{X}}/10
- **İlk Yanıt Süresi (FRT):** {{X}} dk
- **Çözüm Süresi:** {{X}} saat

## Aksiyon Listesi
- [ ] FAQ ve onboarding rehber güncellemesi | Sahip: Müşteri Başarısı | Term: {d7}""",
            "marka-stratejisti": f"""# Marka Konumlama Raporu: {prod}

Sektör: **{ind.title()}**
Durum: 🟢 Konumlama Taslağı

## 4-Boyutlu Konumlama Statement
"Mevcut karmaşık araçlarla zaman kaybeden {ind.title()} ekipleri için {prod}, tüm süreci tek merkezde toplayan sade çalışma alanıdır."

## Aksiyon Listesi
- [ ] Ton-of-voice rehberi onayı | Sahip: Marka Stratejisti | Term: {d10}""",
            "yaratici-direktor": f"""# Yaratıcı Konsept Alternatifleri: {prod}

Durum: 🟢 Round 1 Değerlendirme

- **Varyasyon 1:** "Karmaşayı Yok Et"
- **Varyasyon 2:** "Fikirden Teslimata Tek Akış"
- **Varyasyon 3:** "Odaklanmış Ekiplerin Gücü"

## Aksiyon Listesi
- [ ] Round 1 QC ve sunum hazırlığı | Sahip: Yaratıcı Direktör | Term: {d7}""",
            "growth-hacker": f"""# Growth Hacker Deney & A/B Test Planı: {prod}

Durum: 🟢 ICE Önceliklendirme Tamamlandı

| Deney | Impact | Confidence | Ease | ICE |
|-------|--------|------------|------|-----|
| Form alanlarını sadeleştir | 8 | 9 | 9 | **648** |
| Yıllık planı varsayılan yap | 9 | 8 | 9 | **648** |
| Sosyal kanıt bandı ekle | 7 | 7 | 8 | **392** |

## Aksiyon Listesi
- [ ] İlk 2 deneyin canlıya alınması | Sahip: Growth Hacker & Dev | Term: {d7}""",
            "sosyal-medya": f"""# Sosyal Medya İçerik Planı & Takvimi: {prod}

Durum: 🟢 Haftalık Taslak Hazır

- **Pazartesi (LinkedIn):** Sektör içgörüsü ve problem analizi
- **Çarşamba (X):** Adım adım ürün rehberi thread'i
- **Cuma (Instagram):** Kısa demo Reels

## Aksiyon Listesi
- [ ] Görsel ve video onay süreci | Sahip: Sosyal Medya | Term: {d7}""",
            "icerik-stratejisti": f"""# İçerik Atomizasyon & SEO Strateji Planı: {prod}

Durum: 🟢 Yazım Planı Hazır

1. **Cornerstone Rehber:** 2000 kelimelik ana kaynak
2. **LinkedIn Serisi:** 3 kısa paylaşım
3. **E-bülten:** Haftalık özet

## Aksiyon Listesi
- [ ] Editöryal takvim onayı | Sahip: İçerik Stratejisti | Term: {d10}""",
            "influencer": f"""# Influencer Vetting & Bütçe Dağılım Raporu: {prod}

Durum: 🟡 Aday Değerlendirme

- **Tier 1 (Niş Uzmanlar):** Etkileşim oranı ve kitle uyumu yüksek creator'lar
- **Tier 2 (Mikro Creator'lar):** Yüksek dönüşüm potansiyelli kısa video iş birlikleri

## Aksiyon Listesi
- [ ] Brief paylaşımı ve teklif toplama | Sahip: Influencer | Term: {d10}""",
            "hesap-yoneticisi": f"""# Müşteri Brief Kayıt Belgesi: {prod}

Hazırlayan: **Hesap Yöneticisi**

## Zorunlu 5 Soru
1. İş hedefi: {{X}}
2. Bütçe: ₺{{Y}}
3. Süre: {{Z}} hafta
4. Başarı ölçütü: {{KPI}}
5. Karar verici: {{Kişi}}

## Aksiyon Listesi
- [ ] İç ekip kick-off toplantısı | Sahip: Hesap Yöneticisi | Term: {d7}""",
            "kriz-iletisimi": f"""# Kriz İletişimi Acil Durum Eylem Planı: {prod}

Durum: 🔴 Simüle Alarm

## Holding Statement
"{prod} hizmetlerimizde yaşanan aksaklığı incelemekteyiz. Güncellemeleri düzenli olarak paylaşacağız."

## Aksiyon Listesi
- [ ] Teknik post-mortem ve PR sync | Sahip: Kriz İletişimi & CTO | Term: {d7}""",
            "ceo-urun": f"""# CEO & Ürün Yol Haritası (Roadmap): {prod}

Durum: 🟢 Önceliklendirme Tamamlandı

| Özellik | Reach | Impact | Confidence | Effort | RICE |
|---------|-------|--------|------------|--------|------|
| Otomatik Raporlama | 800 | 3.0 | %80 | 3 | **640** |
| Hızlı Onboarding | 1000 | 1.5 | %90 | 1 | **1350** |

## Aksiyon Listesi
- [ ] Sprint 1 planlama | Sahip: CEO / Ürün & CTO | Term: {d7}""",
            "kurmay-baskani": f"""# Kurmay Başkanı OKR Sync ve Çelişki Çözüm Raporu: {prod}

Durum: 🟢 Hizalanma Sağlandı

## Sync Bulguları
- Departmanlar arası bütçe ve öncelik çakışmaları değerlendirilip ortak OKR hedefine hizalandı.

## Aksiyon Listesi
- [ ] OKR takip tablosunun güncellenmesi | Sahip: Kurmay Başkanı | Term: {d7}""",
            "istihbarat": f"""# İstihbarat Rakip Analizi & Pazar Haritalama: {prod}

Sektör: **{ind.title()}**

## SWOT Özeti
- **Güçlü:** Sade arayüz ve modüler otomasyon
- **Zayıf:** Yeni marka bilinirliği
- **Fırsat:** Dağınık araç yorgunluğu
- **Tehdit:** Yerleşik paket oyuncular

## Aksiyon Listesi
- [ ] Rakip fiyat ve özellik izleme | Sahip: İstihbarat | Term: {d14}""",
            "mudur": f"""# Ajans Haftalık Rapor & Müdür Genel Özeti: {prod}

Durum: 🟢 Nominal Operasyon

## Genel Durum
- Tüm departman workflow'ları aktif ve senkronize.
- Kritik gecikme bildirimi yok.

## Aksiyon Listesi
- [ ] Haftalık ajans sync toplantısı | Sahip: Müdür | Term: {d7}""",
        }

        if agent_slug in generic_templates:
            return generic_templates[agent_slug]

        clean_cmd = command if command else "/test"
        clean_task = task if task else "Departman Görev Dağılımı"
        return f"""# {name} Raporu: {prod}

Aktif Komut: `{clean_cmd}`
Rol: {name}

## 1. Çalıştırılan Görev
**"{clean_task}"** görevi ADA Turbo standartlarına göre hazırlanmıştır.

## 2. Bulgular ve Analiz
- **Metrik Sağlığı:** 🟢 İlgili departman KPI'ları takip altında.

## 3. Aksiyon Listesi
- [ ] Son değerlendirme ve onay | Sahip: {name} | Term: {d10}"""
