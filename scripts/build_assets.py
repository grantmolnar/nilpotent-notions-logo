#!/usr/bin/env python3
"""Compatibility wrapper for building identity assets from a source checkout."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC = REPO_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from nilnot_logo.cli import main


if __name__ == "__main__":
    raise SystemExit(main(["build", "--all"]))
