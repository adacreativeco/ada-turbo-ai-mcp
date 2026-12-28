#!/usr/bin/env python3
"""Backward-compatible entry point delegating to ``ada_turbo.cli``."""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ada_turbo.cli import main  # noqa: E402

if __name__ == "__main__":
    main()
