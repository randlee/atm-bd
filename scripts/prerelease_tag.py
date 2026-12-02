#!/usr/bin/env python3
"""Select an unpublished version and push its prerelease tag."""

import argparse
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path


def run(*args):
    return subprocess.run(
        args, check=True, text=True, stdout=subprocess.PIPE
    ).stdout.strip()


def registry_has(url):
    request = urllib.request.Request(
        url, headers={"User-Agent": "atm-bd-prerelease/1.0"}
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status == 200
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return False
        raise


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    root = Path(run("git", "rev-parse", "--show-toplevel"))
    cargo = root / "Cargo.toml"
    pyproject = root / "crates/atm-bd-types/pyproject.toml"
    cargo_text = cargo.read_text()
    match = re.search(
        r'(?ms)^\[workspace\.package\]\n.*?^version = "(\d+)\.(\d+)\.(\d+)"', cargo_text
    )
    if not match:
        raise SystemExit("Workspace version not found")
    version = ".".join(match.groups())
    if args.dry_run:
        print(
            f"Would select an unpublished version starting at {version}, update version files, and push its prerelease tag"
        )
        return
    branch = run("git", "branch", "--show-current")
    if (
        not branch
        or branch in ("main", "develop")
        or run("git", "status", "--porcelain")
    ):
        raise SystemExit("A clean, attached, non-protected branch is required")
    run("git", "fetch", "origin", "--tags")
    major, minor, patch = map(int, match.groups())
    while True:
        version = f"{major}.{minor}.{patch}"
        tags = run(
            "git",
            "ls-remote",
            "--tags",
            "origin",
            f"refs/tags/v{version}",
            f"refs/tags/prerelease/v{version}",
        )
        local_tags = run(
            "git", "tag", "--list", f"v{version}", f"prerelease/v{version}"
        )
        if (
            not tags
            and not local_tags
            and not registry_has(
                f"https://crates.io/api/v1/crates/atm-bd-types/{version}"
            )
            and not registry_has(f"https://pypi.org/pypi/atm-bd-types/{version}/json")
        ):
            break
        patch += 1
    old_version = ".".join(match.groups())
    if version != old_version:
        cargo.write_text(
            cargo_text[: match.start(1)] + version + cargo_text[match.end(3) :]
        )
        text = pyproject.read_text()
        pattern = r'(?m)^version = "' + re.escape(old_version) + r'"$'
        text, count = re.subn(pattern, f'version = "{version}"', text)
        if count != 1:
            raise SystemExit("Python version does not match workspace")
        pyproject.write_text(text)
        run("cargo", "generate-lockfile", "--offline")
        run("git", "add", "Cargo.toml", "Cargo.lock", str(pyproject))
        run("git", "commit", "-m", f"chore: prepare prerelease {version}")
    run("git", "push", "origin", f"HEAD:refs/heads/{branch}")
    tag = f"prerelease/v{version}"
    run("git", "tag", tag)
    run("git", "push", "origin", f"refs/tags/{tag}")
    print(f"created and pushed {tag} from {run('git', 'rev-parse', 'HEAD')}")


if __name__ == "__main__":
    try:
        main()
    except (subprocess.CalledProcessError, OSError) as error:
        sys.exit(str(error))
