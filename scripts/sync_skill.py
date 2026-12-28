#!/usr/bin/env python3
"""Single-source-of-truth sync script: copies references/*.md -> skill/kaynak/references/ and rebuilds .skill archive."""

from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
REFS_SRC = REPO_ROOT / "references"
SKILL_ROOT = REPO_ROOT / "skill"
SKILL_SRC = SKILL_ROOT / "kaynak"
SKILL_REFS = SKILL_SRC / "references"
SKILL_ARCHIVE = SKILL_ROOT / "ada-turbo-skill.skill"


def sync_references() -> int:
    SKILL_REFS.mkdir(parents=True, exist_ok=True)
    # Remove stale files in skill/kaynak/references
    src_names = {p.name for p in REFS_SRC.glob("*.md")}
    for old in SKILL_REFS.glob("*.md"):
        if old.name not in src_names:
            old.unlink()
    count = 0
    for src in sorted(REFS_SRC.glob("*.md")):
        dst = SKILL_REFS / src.name
        shutil.copy2(src, dst)
        count += 1
    return count


def build_skill_archive() -> int:
    if SKILL_ARCHIVE.exists():
        SKILL_ARCHIVE.unlink()
    files_added = 0
    with zipfile.ZipFile(SKILL_ARCHIVE, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(SKILL_SRC.rglob("*")):
            if path.is_file():
                rel = path.relative_to(SKILL_SRC)
                zf.write(path, arcname=rel.as_posix())
                files_added += 1
    return files_added


def main() -> None:
    ref_count = sync_references()
    zip_count = build_skill_archive()
    size_kb = SKILL_ARCHIVE.stat().st_size / 1024
    print(f"Synced {ref_count} reference files into skill/kaynak/references/.")
    print(f"Rebuilt {SKILL_ARCHIVE.relative_to(REPO_ROOT)} ({zip_count} files, {size_kb:.1f} KB).")


if __name__ == "__main__":
    main()
