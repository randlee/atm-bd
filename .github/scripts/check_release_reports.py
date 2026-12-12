#!/usr/bin/env python3
"""Verify every shipped profile has clean, committed release reports."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

GENERATE = "python3 scripts/generate-release-reports.py"


def profiles(root: Path) -> list[str]:
    directory = root / "plugins"
    return sorted(
        path.name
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
