#!/usr/bin/env python3
"""Build a single sprite atlas PNG + JSON index from animasyonlar/anim/*_strip.png."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
ANIM_DIR = REPO_ROOT / "animasyonlar" / "anim"
OUT_DIR = REPO_ROOT / "static"

# Match index.html CSS: --sprite-w: 48px; --sprite-h: 57px; 4 frames => 192x57 per strip.
# We store at 2x (384x114) with NEAREST scaling for razor-sharp HiDPI pixel art.
STRIP_W = 384
STRIP_H = 114
FRAMES = 4

AGENT_SLUGS = [
    "strateji-direktoru",
    "marka-stratejisti",
    "yaratici-direktor",
    "copywriter",
    "art-director",
    "yapimci",
    "performans-pazarlama",
    "seo",
    "e-posta-crm",
    "growth-hacker",
    "sosyal-medya",
    "icerik-stratejisti",
    "influencer",
    "medya-planlama",
    "hesap-yoneticisi",
    "proje-yoneticisi",
    "musteri-basarisi",
    "kriz-iletisimi",
    "pr",
    "analitik",
    "cfo",
    "ceo-urun",
    "cto",
    "kurmay-baskani",
    "istihbarat",
    "mudur",
]


def build_atlas() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    # 2 columns: idle (x=0), walk (x=STRIP_W)
    atlas_w = STRIP_W * 2
    atlas_h = STRIP_H * len(AGENT_SLUGS)
    atlas = Image.new("RGBA", (atlas_w, atlas_h), (0, 0, 0, 0))

    mapping: dict[str, int] = {}
    for row, slug in enumerate(AGENT_SLUGS):
        idle_path = ANIM_DIR / f"{slug}_idle_strip.png"
        walk_path = ANIM_DIR / f"{slug}_walk_strip.png"
        if not idle_path.exists() or not walk_path.exists():
            print(f"ERROR: missing strips for '{slug}'", file=sys.stderr)
            sys.exit(1)

        idle_img = Image.open(idle_path).convert("RGBA")
        walk_img = Image.open(walk_path).convert("RGBA")

        if idle_img.size != walk_img.size:
            print(f"ERROR: mismatched sizes for '{slug}': {idle_img.size} vs {walk_img.size}", file=sys.stderr)
            sys.exit(1)

        idle_resized = idle_img.resize((STRIP_W, STRIP_H), Image.Resampling.NEAREST)
        walk_resized = walk_img.resize((STRIP_W, STRIP_H), Image.Resampling.NEAREST)

        y = row * STRIP_H
        atlas.paste(idle_resized, (0, y))
        atlas.paste(walk_resized, (STRIP_W, y))
        mapping[slug] = row

    atlas_path = OUT_DIR / "sprite_atlas.png"
    atlas.save(atlas_path, format="PNG", optimize=True)

    meta = {
        "image": "static/sprite_atlas.png",
        "atlasWidth": atlas_w,
        "atlasHeight": atlas_h,
        "stripWidth": STRIP_W,
        "stripHeight": STRIP_H,
        "frames": FRAMES,
        "idleOffsetX": 0,
        "walkOffsetX": STRIP_W,
        "rows": mapping,
    }
    meta_path = OUT_DIR / "sprite_atlas.json"
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    size_kb = atlas_path.stat().st_size / 1024
    print(f"Built {atlas_path.relative_to(REPO_ROOT)} ({atlas_w}x{atlas_h}, {size_kb:.1f} KB) with {len(AGENT_SLUGS)} agents.")


if __name__ == "__main__":
    build_atlas()
