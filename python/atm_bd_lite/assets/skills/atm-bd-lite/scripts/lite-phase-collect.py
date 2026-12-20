#!/usr/bin/env python3
"""Collect a lite phase using the shared phase-report collector."""
# REQ-ABD-0081: the phase-ending report of the repository that owns the phase

import argparse
import json
from pathlib import Path

from atm_bd import phase_report
from atm_bd.venvs import repo_root


def main():
    parser = argparse.ArgumentParser()
    for key in ("phase", "team", "root"):
        parser.add_argument(f"--{key}", required=True)
    parser.add_argument("--out", default="phase.json")
    args = parser.parse_args()
    # ADR-ABD-0001: atm-bd uses its primary checkout
    result = phase_report.collect(
        repo_root(Path.cwd()), args.team, args.phase, args.root
    )
    target = Path(args.out)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
