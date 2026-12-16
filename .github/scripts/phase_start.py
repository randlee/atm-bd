#!/usr/bin/env python3
"""Start an atm-bd phase in this repository only when its shared install is current."""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import tomllib
from pathlib import Path
from urllib.request import urlopen

REPO = Path(__file__).resolve().parents[2]
PYPI = "https://pypi.org/pypi/atm-bd/json"


def latest_version() -> str:
    with urlopen(PYPI, timeout=10) as response:
        value = json.load(response)["info"]["version"]
    if not isinstance(value, str) or not value:
        raise ValueError("PyPI did not provide a version")
    return value


def shared_tool(run) -> Path:
    result = run(["uv", "tool", "dir"], capture_output=True, text=True, check=True)
    if not result.stdout.strip():
        raise ValueError("uv did not report its tool directory")
    return (
        Path(result.stdout.strip())
        / "atm-bd"
        / ("Scripts/atm-bd.exe" if os.name == "nt" else "bin/atm-bd")
    )


def tool_version(run, executable: Path) -> str:
    result = run(
        [str(executable), "--version"], capture_output=True, text=True, check=True
    )
    match = re.fullmatch(r"atm-bd\s+(\S+)\s*", result.stdout)
    if not match:
        raise ValueError(f"unrecognized atm-bd version: {result.stdout.strip()!r}")
    return match.group(1)


def upgrade_command(latest: str, executable: Path) -> str:
    """Preserve uv's recorded plugin requirements when replacing a constrained tool."""
    receipt = executable.resolve().parent.parent / "uv-receipt.toml"
    if not receipt.is_file():
        raise ValueError(
            f"missing uv receipt {receipt}; run `uv tool list --show-with --show-version-specifiers` and restore the shared tool"
        )
    requirements = tomllib.loads(receipt.read_text(encoding="utf-8"))["tool"][
        "requirements"
    ]
    if not isinstance(requirements, list) or any(
        not isinstance(item, dict) for item in requirements
    ):
        raise ValueError(
            f"invalid uv receipt {receipt}; restore the shared tool and its plugin requirements"
        )
    primary = next(
        (item for item in requirements if item.get("name") == "atm-bd"), None
    )
    if primary is None:
        raise ValueError("uv receipt has no atm-bd requirement")
    if not any(
        primary.get(key) for key in ("specifier", "directory", "editable", "url", "git")
    ):
        return "uv tool upgrade atm-bd"
    command = ["uv", "tool", "install", "--force", f"atm-bd=={latest}"]
    for item in requirements:
        if item.get("name") == "atm-bd":
            continue
        if set(item) - {
            "name",
            "specifier",
            "extras",
            "marker",
            "directory",
            "editable",
            "url",
        }:
            raise ValueError(
                "cannot safely reconstruct the uv tool's plugin requirements; run `uv tool list --show-with --show-version-specifiers` and preserve them when reinstalling"
            )
        if item.get("editable") or item.get("directory"):
            if item.get("extras") or item.get("marker") or item.get("specifier"):
                raise ValueError(
                    "cannot safely reconstruct the uv tool's plugin requirements; run `uv tool list --show-with --show-version-specifiers` and preserve them when reinstalling"
                )
            option = "--with-editable" if item.get("editable") else "--with"
            command.extend([option, item.get("editable") or item["directory"]])
            continue
        extras = "[" + ",".join(item["extras"]) + "]" if item.get("extras") else ""
        requirement = item["name"] + extras
        requirement += (
            " @ " + item["url"] if item.get("url") else item.get("specifier", "")
        )
        if item.get("marker"):
            requirement += "; " + item["marker"]
        command.extend(["--with", requirement])
    return shlex.join(command)


def main(
    argv: list[str] | None = None,
    *,
    repo: Path = REPO,
    run=None,
    latest=None,
    executable: Path | None = None,
) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", required=True)
    args = parser.parse_args(argv)
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", args.phase) or args.phase in {".", ".."}:
        parser.error("--phase must be a phase name")
    run = run or subprocess.run
    latest = latest or latest_version
    try:
        phase = tomllib.loads(
            (repo / ".atm-bd" / f"phase-{args.phase}.toml").read_text(encoding="utf-8")
        )
        profile = phase["plugin"]["profile"]
        if not isinstance(profile, str) or not profile:
            raise ValueError("phase file has no profile")
        record_path = repo / ".atm-bd/installed.toml"
        record = (
            tomllib.loads(record_path.read_text(encoding="utf-8"))
            if record_path.is_file()
            else {}
        )
        installed = (
            record.get("atm-bd", {}).get("plugins", {}).get(profile, {}).get("version")
        )
        if not isinstance(installed, str) or not installed:
            installed = "<missing>"
        executable = executable or shared_tool(run)
        tool, published = tool_version(run, executable), latest()
        if len({tool, published, installed}) != 1:
            upgrade = upgrade_command(published, executable)
            install = shlex.join(
                [str(executable), "install", profile, "--repo", str(repo)]
            )
            pin_note = (
                " (uv tool upgrade atm-bd respects the existing constraint)"
                if upgrade.startswith("uv tool install ")
                else ""
            )
            print(
                f"PHASE_START_VERSION_MISMATCH: tool={tool}, PyPI={published}, {profile}={installed}; "
                f"upgrade the tool: {upgrade}{pin_note}; reinstall the profile: {install}; then retry",
                file=sys.stderr,
            )
            return 1
    except (
        OSError,
        KeyError,
        ValueError,
        TypeError,
        subprocess.SubprocessError,
    ) as error:
        print(
            f"PHASE_START_CHECK_FAILED: {error}; check the phase, installation, tool and PyPI connection",
            file=sys.stderr,
        )
        return 1
    return run(
        [str(executable), "start", "--phase", args.phase], cwd=repo, check=False
    ).returncode


if __name__ == "__main__":
    raise SystemExit(main())
