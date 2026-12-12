#!/usr/bin/env python3
"""Generate versioned install and compiler reports for every shipped profile."""

from __future__ import annotations

import html
import json
import sys
from pathlib import Path

from atm_bd import __version__, cli


def failure_report(
    root: Path, version: str, profile: str, kind: str, error: object
) -> None:
    directory = root / "site" / "reports" / version / profile
    directory.mkdir(parents=True, exist_ok=True)
    message = str(error)
    if kind == "install":
        path = directory / "install.html"
        title = f"Install failed: {profile}"
        path.write_text(
            '<!doctype html><html><head><meta charset="utf-8">'
            f'<meta name="report-status" content="failed"><title>{html.escape(title)}</title></head>'
            f"<body><h1>{html.escape(title)}</h1><pre>{html.escape(message)}</pre></body></html>\n",
            encoding="utf-8",
        )
        return
    issue = {"status": "REPORT GENERATION FAILED", "where": profile, "message": message}
    (directory / "compiler.json").write_text(
        json.dumps(
            {"profile": profile, "version": __version__, "issues": [issue]}, indent=2
        )
        + "\n",
        encoding="utf-8",
    )
    (directory / "compiler.html").write_text(
        '<!doctype html><html><head><meta charset="utf-8">'
        f"<title>Compile failed: {html.escape(profile)}</title></head>"
        f"<body><h1>Compile failed: {html.escape(profile)}</h1><pre>{html.escape(message)}</pre></body></html>\n",
        encoding="utf-8",
    )


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    if not __version__:
        print(
            "cannot generate release reports: atm-bd version is unknown",
            file=sys.stderr,
        )
        return 1
    version = cli._reports_version()
    source_profiles = {
        path.name
        for path in (root / "plugins").iterdir()
        if (path / "profile.toml").is_file()
    }
    profiles = sorted(source_profiles | set(cli.plugins.registry()))
    if not profiles:
        print(
            "cannot generate release reports: no profiles are installed or shipped",
            file=sys.stderr,
        )
        return 1
    failures = 0
    for profile in profiles:
        try:
            cli.install(profile, root)
        except Exception as error:  # noqa: BLE001 - retain the failure and continue to the other profiles.
            failure_report(root, version, profile, "install", error)
            failures += 1
        try:
            if cli.compile_profile(profile, root):
                failures += 1
        except Exception as error:  # noqa: BLE001 - retain the failure and continue to the other profiles.
            failure_report(root, version, profile, "compile", error)
            failures += 1
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
