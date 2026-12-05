#!/usr/bin/env python3
"""Python 3.8-compatible ATM launcher for the Lite implementation."""

from pathlib import Path
from runpy import run_path

TIMEOUT_MS = 2500

if __name__ == "__main__":
    launch = run_path(str(Path(__file__).with_name("atm_bd_bootstrap.py")))["launch"]
    launch("atm-bd-task-assign-hook-impl.py", hook=True)
