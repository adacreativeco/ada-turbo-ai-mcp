"""Path resolution, UTF-8 stdio guard, and lightweight .env loader for ADA Turbo."""

from __future__ import annotations

import io
import os
import sys
from pathlib import Path

_STDIO_WRAPPED = False
_DOTENV_LOADED = False


def ensure_utf8_stdio() -> None:
    """Safely configure UTF-8 stdout/stderr on Windows without double-wrapping."""
    global _STDIO_WRAPPED
    if _STDIO_WRAPPED or not sys.platform.startswith("win"):
        return
    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        if stream is None:
            continue
        encoding = (getattr(stream, "encoding", "") or "").lower().replace("-", "")
        if encoding == "utf8":
            continue
        buf = getattr(stream, "buffer", None)
        if buf is not None and not getattr(stream, "closed", False):
            try:
                setattr(
                    sys,
                    stream_name,
                    io.TextIOWrapper(buf, encoding="utf-8", errors="replace"),
                )
            except Exception:
                pass
    _STDIO_WRAPPED = True


def get_package_dir() -> Path:
    """Return the ada_turbo package directory."""
    return Path(__file__).resolve().parent


def get_repo_root() -> Path:
    """Return the repository root when running from source."""
    return get_package_dir().parent


def get_assets_root() -> Path:
    """Return the root directory containing index.html, static/, and references/.

    Uses bundled ``ada_turbo/assets`` when installed as a wheel, otherwise falls
    back to the repository root.
    """
    bundled = get_package_dir() / "assets"
    if bundled.is_dir() and (bundled / "index.html").exists():
        return bundled
    return get_repo_root()


def get_references_dir() -> Path:
    """Return the directory containing reference markdown files."""
    return get_assets_root() / "references"


def get_state_dir() -> Path:
    """Return a writable state directory (default ``~/.ada-turbo``)."""
    env_dir = os.environ.get("ADA_TURBO_STATE_DIR", "").strip()
    state_dir = Path(env_dir).expanduser() if env_dir else Path.home() / ".ada-turbo"
    try:
        state_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    return state_dir


def get_status_file() -> Path:
    """Return the path to the atomic runtime status JSON file."""
    return get_state_dir() / "agent_status.json"


def get_deliverables_dir() -> Path:
    """Return the deliverables directory (project ``.ada-turbo/outputs`` or global)."""
    cwd_base = Path.cwd() / ".ada-turbo"
    if cwd_base.is_dir():
        target = cwd_base / "outputs"
        try:
            target.mkdir(parents=True, exist_ok=True)
            return target
        except OSError:
            pass
    target = get_state_dir() / "outputs"
    try:
        target.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    return target


def get_brand_profile_paths() -> list[Path]:
    """Return candidate paths for brand.md in priority order (project then global)."""
    return [
        Path.cwd() / ".ada-turbo" / "brand.md",
        get_state_dir() / "brand.md",
    ]


def get_custom_agents_dirs() -> list[Path]:
    """Return candidate directories for custom user-defined agent markdown files."""
    return [
        Path.cwd() / ".ada-turbo" / "agents",
        get_state_dir() / "agents",
    ]


def load_dotenv_if_present() -> None:
    """Load simple KEY=VALUE entries from CWD ``.env`` and ``~/.ada-turbo/.env``.

    Never overwrites variables that are already present in ``os.environ``.
    """
    global _DOTENV_LOADED
    if _DOTENV_LOADED:
        return
    _DOTENV_LOADED = True

    candidates = [Path.cwd() / ".env", get_state_dir() / ".env"]
    for env_path in candidates:
        if not env_path.is_file():
            continue
        try:
            text = env_path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("export "):
                line = line[7:].strip()
            if "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip()
            if not key or key in os.environ:
                continue
            if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
                val = val[1:-1]
            os.environ[key] = val
