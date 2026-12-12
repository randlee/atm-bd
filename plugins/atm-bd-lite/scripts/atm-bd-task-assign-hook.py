#!/usr/bin/env python3
"""Python 3.8-compatible ATM launcher for the Lite implementation."""

import sys
from pathlib import Path
from runpy import run_path

TIMEOUT_MS = 2500

if __name__ == "__main__":
    try:
        launch = run_path(str(Path(__file__).with_name("atm_bd_bootstrap.py")))[
            "launch"
        ]
        launch("atm-bd-task-assign-hook-impl.py")
    except BaseException as error:  # noqa: BLE001 - a missing bootstrap must refuse
        fallback = run_path(str(Path(__file__).with_name("atm_bd_refusal.py")))
        fallback["refuse"](
            f"{type(error).__name__}: {error}", kind=fallback["request_kind"]()
        )
