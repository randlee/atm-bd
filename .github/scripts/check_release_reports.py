#!/usr/bin/env python3
"""Verify every shipped profile has clean, committed release reports."""

from __future__ import annotations

import argparse
import json
import subprocess
import tomllib
from pathlib import Path

GENERATE = "python3 -m atm_bd.release_reports"


def profiles(root: Path) -> list[str]:
    directory = root / "plugins"
    return sorted(
        tomllib.loads((path / "profile.toml").read_text(encoding="utf-8"))["name"]
        for path in directory.iterdir()
        if path.is_dir() and (path / "profile.toml").is_file()
    )


def check(root: Path, version: str) -> str | None:
    version_dir = version if version.startswith("v") else f"v{version}"
    for profile in profiles(root):
        directory = Path("site") / "reports" / version_dir / profile
        for filename in ("compiler.html", "compiler.json", "install.html"):
            path = directory / filename
            if not (root / path).is_file():
                return f"RELEASE_REPORT_MISSING: {path}; run: {GENERATE}"
        install = (root / directory / "install.html").read_text(encoding="utf-8")
        if 'name="report-status" content="failed"' in install:
            return f"RELEASE_REPORT_INSTALL_FAILED: {directory / 'install.html'}; run: {GENERATE}"
        compiler_path = root / directory / "compiler.json"
        try:
            compiler = json.loads(compiler_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            return f"RELEASE_REPORT_INVALID: {directory / 'compiler.json'} ({error}); run: {GENERATE}"
        issues = compiler.get("issues") if isinstance(compiler, dict) else None
        if not isinstance(issues, list) or issues:
            count = len(issues) if isinstance(issues, list) else "unknown"
            return f"RELEASE_REPORT_ISSUES: {directory / 'compiler.json'} has {count} issue(s); run: {GENERATE}"
    try:
        tag = subprocess.run(["git", "describe", "--tags", "--abbrev=0", "--match", "v[0-9]*", "HEAD"], cwd=root, check=True, capture_output=True, text=True).stdout.strip()
        added = subprocess.run(["git", "diff", "--name-only", "--diff-filter=A", tag, "HEAD", "--", ".atm-bd/phase-*.toml"], cwd=root, check=True, capture_output=True, text=True).stdout.splitlines()
    except (OSError, subprocess.CalledProcessError) as error:
        return f"PHASE_REPORT_GIT_ERROR: cannot identify phases since previous release: {error}"
    for item in added:
        phase = Path(item).stem.removeprefix("phase-")
        reports = root.glob(f"site/reports/v*/*/phase-{phase}")
        if not any((p / "index.html").is_file() and (p / "phase.json").is_file() for p in reports):
            return f"PHASE_REPORT_MISSING: phase-{phase} needs index.html and phase.json"
    return None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--version",
        required=True,
        help="candidate release version, with or without leading v",
    )
    parser.add_argument(
        "--root", type=Path, default=Path(__file__).resolve().parents[2]
    )
    args = parser.parse_args()
    failure = check(args.root, args.version)
    if failure:
        print(failure)
        return 1
    print(f"Release reports are present and clean for {args.version}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
