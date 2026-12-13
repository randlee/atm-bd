#!/usr/bin/env python3
"""Collect a lite phase using the shared phase-report collector."""

import argparse
import json
from pathlib import Path

from atm_bd import phase_report


def main():
    parser = argparse.ArgumentParser()
    for key in ("phase", "team", "root"):
        parser.add_argument(f"--{key}", required=True)
    parser.add_argument("--out", default="phase.json")
    args = parser.parse_args()
    result = phase_report.collect(Path.cwd(), args.team, args.phase, args.root)
    target = Path(args.out)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
