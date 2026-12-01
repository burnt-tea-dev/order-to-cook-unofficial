#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Command-line entry point for the offline asset converter."""

import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.otc_assets.cli import main


if __name__ == "__main__":
    main()
