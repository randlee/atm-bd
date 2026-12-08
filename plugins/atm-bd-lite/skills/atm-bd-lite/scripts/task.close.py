#!/usr/bin/env python3
"""Wheel compiler entry point for the installed Lite task.close hook."""

from pathlib import Path
from runpy import run_path

TIMEOUT_MS = 2500

if __name__ == "__main__":
    launch = run_path(str(Path(__file__).with_name("atm_bd_bootstrap.py")))["launch"]
    launch("atm-bd-task-hook-impl.py", hook=True)
