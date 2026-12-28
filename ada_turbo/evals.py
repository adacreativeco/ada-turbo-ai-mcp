"""Prompt & output quality evaluation suite for ADA Turbo (zero external dependencies)."""

from __future__ import annotations

import re
from typing import Any

from .catalog import COMMAND_MAP, COMMAND_TO_SLUG
from .workflow_manager import WorkflowManager

BANNED_BUZZWORDS = (
    "best-in-class",
    "world-class",
    "next-gen",
    "revolutionary",
)


TURKISH_DIACRITICS = set("çğıöşüÇĞİÖŞÜ")


def evaluate_output(
    text: str,
    *,
    lang: str = "tr",
    require_variations: bool = False,
    min_variations: int = 3,
) -> list[str]:
    """Return a list of quality violations for a single agent output (empty = PASS)."""
    issues: list[str] = []
    if not text or not text.strip():
        return ["Empty output"]

    low = text.lower()
    for word in BANNED_BUZZWORDS:
        if word in low:
            issues.append(f"Contains banned buzzword: '{word}'")

    if not re.search(r"^#\s+", text, flags=re.MULTILINE):
        issues.append("Missing top-level Markdown heading ('# ')")

    if require_variations:
        var_count = len(re.findall(r"(?:Varyasyon|Variation)\s+\d+", text))
        if var_count < min_variations:
            issues.append(f"Expected >= {min_variations} variations, found {var_count}")

    if lang == "en":
        if "goodleştirme" in low:
            issues.append("Corrupted translation artifact: 'Goodleştirme'")
        leaked = [ln.strip()[:60] for ln in text.splitlines() if any(ch in TURKISH_DIACRITICS for ch in ln)]
        if leaked:
            issues.append(f"Turkish text leaked into EN output ({len(leaked)} line(s)): {leaked[0]}")

    return issues


def run_eval_suite() -> dict[str, Any]:
    """Evaluate all 26 built-in agent templates (TR + EN) and verify section slicing savings."""
    wm = WorkflowManager()
    failures: list[dict[str, Any]] = []
    checked = 0

    for cmd, slug in COMMAND_TO_SLUG.items():
        for lang in ("tr", "en"):
            out = wm.generate_agent_output(slug, slug, cmd, "Acme SaaS, B2B fintech", lang=lang)
            issues = evaluate_output(
                out,
                lang=lang,
                require_variations=(cmd == "/copy"),
                min_variations=3,
            )
            checked += 1
            if issues:
                failures.append({"command": cmd, "slug": slug, "lang": lang, "issues": issues})

    # Verify section slicing produces meaningful token reduction on multi-agent departments
    slicing_stats: dict[str, dict[str, Any]] = {}
    multi_agent_samples = ["/copy", "/cfo", "/seo-altyapisi", "/kriz", "/strateji"]
    for cmd in multi_agent_samples:
        dept = COMMAND_MAP[cmd]
        full_len = len(wm.load_reference(dept, lang="tr"))
        sliced_len = len(wm.load_agent_section(dept, cmd, lang="tr"))
        reduction_pct = round((1 - sliced_len / max(full_len, 1)) * 100, 1)
        slicing_stats[cmd] = {
            "full_chars": full_len,
            "sliced_chars": sliced_len,
            "reduction_pct": reduction_pct,
        }
        if reduction_pct < 30.0:
            failures.append(
                {
                    "command": cmd,
                    "slug": dept,
                    "lang": "tr",
                    "issues": [f"Low section-slicing reduction: {reduction_pct}% (< 30%)"],
                }
            )

    return {
        "checked": checked,
        "passed": len(failures) == 0,
        "failures": failures,
        "slicing_stats": slicing_stats,
    }


if __name__ == "__main__":
    import json

    result = run_eval_suite()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result["passed"] else 1)
