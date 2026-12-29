"""Deterministic zero-hallucination tools for ADA Turbo (CFO math, SEO audit, Domain DNS check)."""

from __future__ import annotations

import ipaddress
import json
import re
import socket
import urllib.error
import urllib.request
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urljoin, urlparse

from . import __version__

# ==============================================================================
# SSRF PROTECTION HELPERS
# ==============================================================================

def validate_public_url(url: str) -> tuple[bool, str]:
    """Validate URL scheme (http/https) and reject private/loopback/reserved IPs."""
    if not url or not isinstance(url, str):
        return False, "URL is required."
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https"):
        return False, f"Blocked URL scheme '{parsed.scheme}'. Only http and https are allowed."
    hostname = parsed.hostname
    if not hostname:
        return False, "URL hostname is missing."
    if hostname.lower() in ("localhost", "127.0.0.1", "::1", "0.0.0.0"):
        return False, f"Blocked loopback/local host '{hostname}'."

    # Literal IP check
    try:
        ip = ipaddress.ip_address(hostname)
        if _is_disallowed_ip(ip):
            return False, f"Blocked non-public IP address '{ip}'."
        return True, ""
    except ValueError:
        pass

    # Resolve DNS and validate all returned addresses
    try:
        infos = socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
    except socket.gaierror as exc:
        return False, f"DNS resolution failed for '{hostname}': {exc}"

    if not infos:
        return False, f"No DNS records found for '{hostname}'."

    for info in infos:
        addr_str = info[4][0]
        try:
            ip = ipaddress.ip_address(addr_str)
            if _is_disallowed_ip(ip):
                return False, f"Blocked resolved non-public IP '{ip}' for host '{hostname}'."
        except ValueError:
            return False, f"Invalid resolved address '{addr_str}'."
    return True, ""


def _is_disallowed_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


# ==============================================================================
# 1. DETERMINISTIC CFO CALCULATOR
# ==============================================================================

def _parse_numeric_payload(data: dict[str, Any] | str) -> dict[str, float]:
    if isinstance(data, str):
        stripped = data.strip()
        if stripped.startswith("{"):
            parsed = json.loads(stripped)
            return {k: float(v) for k, v in parsed.items() if _is_number(v)}
        result: dict[str, float] = {}
        for line in stripped.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            sep = "," if "," in line else "=" if "=" in line else ":"
            if sep not in line:
                continue
            k, v = line.split(sep, 1)
            k = k.strip().lower().replace(" ", "_")
            v = v.strip().replace(",", "")
            if _is_number(v):
                result[k] = float(v)
        return result
    return {k: float(v) for k, v in data.items() if _is_number(v)}


def _is_number(value: Any) -> bool:
    try:
        float(value)
        return True
    except (TypeError, ValueError):
        return False


def calculate_cfo_metrics(mode: str, data: dict[str, Any] | str) -> dict[str, Any]:
    """Compute exact SaaS financial metrics (zero hallucination).

    Modes: ``mrr``, ``unit_economics``, ``runway``, ``pnl``.
    """
    m = (mode or "runway").strip().lower()
    d = _parse_numeric_payload(data)

    if m == "mrr":
        start_mrr = d.get("start_mrr", 0.0)
        new_mrr = d.get("new_mrr", 0.0)
        expansion_mrr = d.get("expansion_mrr", 0.0)
        reactivation_mrr = d.get("reactivation_mrr", 0.0)
        contraction_mrr = abs(d.get("contraction_mrr", 0.0))
        churn_mrr = abs(d.get("churn_mrr", 0.0))

        net_change = new_mrr + expansion_mrr + reactivation_mrr - contraction_mrr - churn_mrr
        ending_mrr = start_mrr + net_change
        nrr_pct = (
            ((start_mrr + expansion_mrr - contraction_mrr - churn_mrr) / start_mrr) * 100
            if start_mrr > 0
            else 0.0
        )
        grr_pct = (
            ((start_mrr - contraction_mrr - churn_mrr) / start_mrr) * 100
            if start_mrr > 0
            else 0.0
        )
        growth_pct = (net_change / start_mrr) * 100 if start_mrr > 0 else 0.0

        metrics = {
            "start_mrr": round(start_mrr, 2),
            "new_mrr": round(new_mrr, 2),
            "expansion_mrr": round(expansion_mrr, 2),
            "reactivation_mrr": round(reactivation_mrr, 2),
            "contraction_mrr": round(contraction_mrr, 2),
            "churn_mrr": round(churn_mrr, 2),
            "net_mrr_change": round(net_change, 2),
            "ending_mrr": round(ending_mrr, 2),
            "growth_pct": round(growth_pct, 2),
            "nrr_pct": round(nrr_pct, 2),
            "grr_pct": round(grr_pct, 2),
        }
        md = (
            f"# CFO MRR Report (Exact Calculation)\n\n"
            f"- **Beginning MRR:** {metrics['start_mrr']:,.2f}\n"
            f"- **(+) New Business:** {metrics['new_mrr']:,.2f}\n"
            f"- **(+) Expansion:** {metrics['expansion_mrr']:,.2f}\n"
            f"- **(+) Reactivation:** {metrics['reactivation_mrr']:,.2f}\n"
            f"- **(-) Contraction:** -{metrics['contraction_mrr']:,.2f}\n"
            f"- **(-) Churn:** -{metrics['churn_mrr']:,.2f}\n"
            f"- **Ending MRR:** **{metrics['ending_mrr']:,.2f}**\n"
            f"- **Net MRR Change:** {metrics['net_mrr_change']:+,.2f} ({metrics['growth_pct']:+.2f}%)\n"
            f"- **NRR:** {metrics['nrr_pct']:.2f}% | **GRR:** {metrics['grr_pct']:.2f}%\n"
        )
        return {"mode": m, "metrics": metrics, "markdown": md}

    if m in ("unit_economics", "unit", "birim-ekonomi"):
        arpu = d.get("arpu", 0.0)
        gross_margin_pct = d.get("gross_margin_pct", 80.0)
        monthly_churn_pct = d.get("monthly_churn_pct", 0.0)
        cac = d.get("cac", 0.0)

        gm = gross_margin_pct / 100.0
        churn = monthly_churn_pct / 100.0
        gross_profit_per_user = arpu * gm
        ltv = (gross_profit_per_user / churn) if churn > 0 else 0.0
        ltv_cac = (ltv / cac) if cac > 0 else 0.0
        payback_months = (cac / gross_profit_per_user) if gross_profit_per_user > 0 else 0.0

        metrics = {
            "arpu": round(arpu, 2),
            "gross_margin_pct": round(gross_margin_pct, 2),
            "monthly_churn_pct": round(monthly_churn_pct, 2),
            "cac": round(cac, 2),
            "ltv": round(ltv, 2),
            "ltv_cac_ratio": round(ltv_cac, 2),
            "payback_months": round(payback_months, 2),
        }
        health = "🟢 Healthy" if ltv_cac >= 3 else "🟡 Watch" if ltv_cac >= 1.5 else "🔴 Unhealthy"
        md = (
            f"# CFO Unit Economics (Exact Calculation)\n\n"
            f"- **Status:** {health}\n"
            f"- **ARPU:** {metrics['arpu']:,.2f} | **Gross Margin:** {metrics['gross_margin_pct']:.1f}%\n"
            f"- **Monthly Churn:** {metrics['monthly_churn_pct']:.2f}% | **CAC:** {metrics['cac']:,.2f}\n"
            f"- **LTV:** **{metrics['ltv']:,.2f}**\n"
            f"- **LTV:CAC:** **{metrics['ltv_cac_ratio']:.2f}x**\n"
            f"- **CAC Payback:** **{metrics['payback_months']:.2f} months**\n"
        )
        return {"mode": "unit_economics", "metrics": metrics, "markdown": md}

    if m == "pnl":
        revenue = d.get("revenue", 0.0)
        cogs = d.get("cogs", 0.0)
        opex = d.get("opex", 0.0)
        gross_profit = revenue - cogs
        gross_margin_pct = (gross_profit / revenue) * 100 if revenue > 0 else 0.0
        ebitda = gross_profit - opex
        ebitda_margin_pct = (ebitda / revenue) * 100 if revenue > 0 else 0.0

        metrics = {
            "revenue": round(revenue, 2),
            "cogs": round(cogs, 2),
            "gross_profit": round(gross_profit, 2),
            "gross_margin_pct": round(gross_margin_pct, 2),
            "opex": round(opex, 2),
            "ebitda": round(ebitda, 2),
            "ebitda_margin_pct": round(ebitda_margin_pct, 2),
        }
        md = (
            f"# CFO P&L Statement (Exact Calculation)\n\n"
            f"- **Revenue:** {metrics['revenue']:,.2f}\n"
            f"- **COGS:** {metrics['cogs']:,.2f}\n"
            f"- **Gross Profit:** **{metrics['gross_profit']:,.2f}** ({metrics['gross_margin_pct']:.1f}%)\n"
            f"- **OpEx:** {metrics['opex']:,.2f}\n"
            f"- **EBITDA:** **{metrics['ebitda']:,.2f}** ({metrics['ebitda_margin_pct']:.1f}%)\n"
        )
        return {"mode": "pnl", "metrics": metrics, "markdown": md}

    # Default: runway
    cash_balance = d.get("cash_balance", 0.0)
    monthly_revenue = d.get("monthly_revenue", d.get("mrr", 0.0))
    monthly_expenses = d.get("monthly_expenses", d.get("opex", 0.0))
    net_burn = d.get("net_burn", monthly_expenses - monthly_revenue)

    def _runway(burn: float) -> float | None:
        return round(cash_balance / burn, 2) if burn > 0 else None

    scenarios = {
        "static": {"net_burn": round(net_burn, 2), "runway_months": _runway(net_burn)},
        "cost_cut_20pct": {"net_burn": round(net_burn * 0.8, 2), "runway_months": _runway(net_burn * 0.8)},
        "growth_30pct_burn": {"net_burn": round(net_burn * 1.3, 2), "runway_months": _runway(net_burn * 1.3)},
        "crisis_50pct_burn": {"net_burn": round(net_burn * 1.5, 2), "runway_months": _runway(net_burn * 1.5)},
    }
    base_runway = scenarios["static"]["runway_months"]
    metrics = {
        "cash_balance": round(cash_balance, 2),
        "monthly_revenue": round(monthly_revenue, 2),
        "monthly_expenses": round(monthly_expenses, 2),
        "net_burn": round(net_burn, 2),
        "runway_months": base_runway,
        "scenarios": scenarios,
    }
    runway_label = "Profitable / Infinite" if base_runway is None else f"{base_runway:.1f} months"
    md = (
        f"# CFO Runway Analysis (Exact Calculation)\n\n"
        f"- **Cash Balance:** {metrics['cash_balance']:,.2f}\n"
        f"- **Monthly Net Burn:** {metrics['net_burn']:,.2f}\n"
        f"- **Base Runway:** **{runway_label}**\n\n"
        f"## Scenarios\n"
        + "\n".join(
            f"- **{k}:** burn={v['net_burn']:,.2f} | runway="
            + ("Infinite" if v["runway_months"] is None else f"{v['runway_months']:.1f} months")
            for k, v in scenarios.items()
        )
        + "\n"
    )
    return {"mode": "runway", "metrics": metrics, "markdown": md}


# ==============================================================================
# 2. SSRF-PROTECTED SEO URL AUDITOR
# ==============================================================================

class _SEOHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.in_title = False
        self.title_parts: list[str] = []
        self.meta_description = ""
        self.canonical = ""
        self.og_tags: dict[str, str] = {}
        self.h1_count = 0
        self.img_total = 0
        self.img_missing_alt = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_l = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if tag_l == "title":
            self.in_title = True
        elif tag_l == "meta":
            name = attr_map.get("name", "").lower()
            prop = attr_map.get("property", "").lower()
            content = attr_map.get("content", "").strip()
            if name == "description":
                self.meta_description = content
            if prop.startswith("og:") and content:
                self.og_tags[prop] = content
        elif tag_l == "link":
            if "canonical" in attr_map.get("rel", "").lower():
                self.canonical = attr_map.get("href", "").strip()
        elif tag_l == "h1":
            self.h1_count += 1
        elif tag_l == "img":
            self.img_total += 1
            if not attr_map.get("alt", "").strip():
                self.img_missing_alt += 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "title":
            self.in_title = False

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_parts.append(data)

    @property
    def title(self) -> str:
        return " ".join("".join(self.title_parts).split())


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Re-validate every HTTP redirect hop against SSRF protections."""

    def __init__(self, max_redirects: int = 3) -> None:
        self.max_redirects = max_redirects
        self._seen = 0

    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: Any,
        code: int,
        msg: str,
        headers: Any,
        newurl: str,
    ) -> urllib.request.Request | None:
        self._seen += 1
        if self._seen > self.max_redirects:
            raise urllib.error.URLError(f"Too many redirects (max {self.max_redirects}).")
        target = urljoin(req.full_url, newurl)
        ok, reason = validate_public_url(target)
        if not ok:
            raise urllib.error.URLError(f"Blocked redirect target: {reason}")
        return super().redirect_request(req, fp, code, msg, headers, target)


def safe_urlopen(
    req_or_url: urllib.request.Request | str,
    timeout: int = 10,
    max_redirects: int = 3,
) -> Any:
    """Open an HTTP(S) URL while re-validating every redirect hop for SSRF safety."""
    opener = urllib.request.build_opener(_SafeRedirectHandler(max_redirects=max_redirects))
    return opener.open(req_or_url, timeout=timeout)


def _safe_fetch(url: str, timeout: int = 8) -> tuple[int, str]:
    req = urllib.request.Request(url, headers={"User-Agent": f"ADA-Turbo-SEO-Auditor/{__version__}"})
    with safe_urlopen(req, timeout=timeout) as resp:
        status = getattr(resp, "status", 200)
        body = resp.read(512 * 1024).decode("utf-8", errors="replace")
        return status, body


def audit_seo_url(url: str, timeout: int = 8) -> dict[str, Any]:
    """Audit a public URL for essential on-page SEO tags, robots.txt, and sitemap.xml."""
    ok, reason = validate_public_url(url)
    if not ok:
        return {"url": url, "error": reason, "score": 0}

    try:
        status_code, html = _safe_fetch(url, timeout=timeout)
    except (urllib.error.URLError, urllib.error.HTTPError, OSError, TimeoutError) as exc:
        return {"url": url, "error": f"Fetch failed: {exc}", "score": 0}

    parser = _SEOHTMLParser()
    parser.feed(html)

    parsed = urlparse(url)
    base_origin = f"{parsed.scheme}://{parsed.netloc}"

    robots_ok = False
    try:
        r_status, _ = _safe_fetch(urljoin(base_origin, "/robots.txt"), timeout=min(timeout, 5))
        robots_ok = 200 <= r_status < 400
    except Exception:
        robots_ok = False

    sitemap_ok = False
    try:
        s_status, _ = _safe_fetch(urljoin(base_origin, "/sitemap.xml"), timeout=min(timeout, 5))
        sitemap_ok = 200 <= s_status < 400
    except Exception:
        sitemap_ok = False

    checks: list[dict[str, Any]] = []
    score = 0

    def _add(label: str, passed: bool, weight: int, detail: str) -> None:
        nonlocal score
        if passed:
            score += weight
        checks.append({"check": label, "passed": passed, "weight": weight, "detail": detail})

    title_len = len(parser.title)
    _add("Title tag (10–65 chars)", 10 <= title_len <= 65, 20, f"'{parser.title}' ({title_len} chars)")
    desc_len = len(parser.meta_description)
    _add("Meta description (50–160 chars)", 50 <= desc_len <= 160, 20, f"{desc_len} chars")
    _add("Canonical link", bool(parser.canonical), 15, parser.canonical or "Missing")
    _add("Single H1 tag", parser.h1_count == 1, 15, f"Found {parser.h1_count}")
    _add("Open Graph tags", len(parser.og_tags) >= 2, 10, f"{len(parser.og_tags)} tags")
    _add(
        "Image alt text",
        parser.img_missing_alt == 0,
        10,
        f"{parser.img_missing_alt}/{parser.img_total} missing alt",
    )
    _add("robots.txt accessible", robots_ok, 5, "OK" if robots_ok else "Not found")
    _add("sitemap.xml accessible", sitemap_ok, 5, "OK" if sitemap_ok else "Not found")

    md_lines = [
        f"# SEO Audit: {url}",
        f"**HTTP Status:** {status_code} | **Score:** **{score}/100**",
        "",
        "## Checks",
    ]
    for c in checks:
        icon = "🟢" if c["passed"] else "🔴"
        md_lines.append(f"- {icon} **{c['check']}** ({c['weight']} pts): {c['detail']}")

    return {
        "url": url,
        "http_status": status_code,
        "score": score,
        "title": parser.title,
        "meta_description": parser.meta_description,
        "canonical": parser.canonical,
        "h1_count": parser.h1_count,
        "og_tags": parser.og_tags,
        "img_total": parser.img_total,
        "img_missing_alt": parser.img_missing_alt,
        "robots_txt": robots_ok,
        "sitemap_xml": sitemap_ok,
        "checks": checks,
        "markdown": "\n".join(md_lines),
    }


# ==============================================================================
# 3. BRAND DOMAIN & HANDLE CHECKER (DNS PRELIMINARY CHECK)
# ==============================================================================

DEFAULT_TLDS = [".com", ".co", ".ai", ".io", ".com.tr"]


def _slugify_brand(name: str) -> str:
    tr_map = str.maketrans("öüşığçÖÜŞİĞÇ", "ousigcousigc")
    s = name.translate(tr_map).lower()
    s = re.sub(r"[^a-z0-9-]+", "", s)
    return s.strip("-")


def check_brand_domains(
    names: list[str],
    tlds: list[str] | None = None,
) -> dict[str, Any]:
    """Perform preliminary DNS checks for candidate brand domains and social handles.

    Note: DNS non-resolution is only a preliminary indicator — verify with an
    accredited registrar and trademark office before registration.
    """
    use_tlds = [t if t.startswith(".") else f".{t}" for t in (tlds or DEFAULT_TLDS)]
    results: list[dict[str, Any]] = []
    md_lines = [
        "# Brand Domain & Handle Check (Preliminary DNS)",
        "> Note: DNS non-resolution does NOT guarantee legal trademark or registrar availability.",
        "",
    ]

    for raw_name in names[:15]:
        slug = _slugify_brand(raw_name)
        if not slug:
            continue
        domains: dict[str, str] = {}
        for tld in use_tlds:
            fqdn = f"{slug}{tld}"
            try:
                socket.getaddrinfo(fqdn, 80)
                domains[fqdn] = "registered_or_resolving"
            except socket.gaierror:
                domains[fqdn] = "no_dns_record"
            except Exception:
                domains[fqdn] = "unknown"

        results.append(
            {
                "name": raw_name,
                "slug": slug,
                "handle": f"@{slug}",
                "domains": domains,
            }
        )
        summary = ", ".join(
            f"`{fqdn}` ({'🟢 No DNS' if st == 'no_dns_record' else '🔴 Taken' if st == 'registered_or_resolving' else '⚪ Unknown'})"
            for fqdn, st in domains.items()
        )
        md_lines.append(f"- **{raw_name}** (`@{slug}`): {summary}")

    return {"results": results, "markdown": "\n".join(md_lines)}
