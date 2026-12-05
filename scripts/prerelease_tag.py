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


def release_candidate(version, taken):
    """Return the first unused X.Y.Z-rc.N at or after `version`; refuse a released X.Y.Z."""
    stable, number = version.split("-rc.")
    number = int(number)
    if taken(stable):
        raise SystemExit(f"{stable} is already released; cannot cut {version}")
    while taken(f"{stable}-rc.{number}"):
        number += 1
    return f"{stable}-rc.{number}"


def published(version, wheel_version):
    """Return whether a tag or a registry already uses these versions."""
    tags = (f"v{version}", f"prerelease/v{version}")
    return bool(
        run("git", "ls-remote", "--tags", "origin", *(f"refs/tags/{t}" for t in tags))
        or run("git", "tag", "--list", *tags)
        or registry_has(f"https://crates.io/api/v1/crates/atm-bd-types/{version}")
        or registry_has(f"https://pypi.org/pypi/atm-bd/{wheel_version}/json")
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    root = Path(run("git", "rev-parse", "--show-toplevel"))
    cargo = root / "Cargo.toml"
    pyproject = root / "crates/atm-bd-types/pyproject.toml"
    cargo_text = cargo.read_text()
    match = re.search(
        r'(?ms)^\[workspace\.package\]\n.*?^version = "((\d+)\.(\d+)\.(\d+)(?:-rc\.\d+)?)"',
        cargo_text,
    )
    if not match:
        raise SystemExit("Workspace version not found")
    version = match.group(1)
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
    # The atm-bd wheel version (pyproject) may differ from the crate version (Cargo.toml);
    # both advance by the same patch step. A release candidate requires them equal.
    wheel_match = re.search(
        r'(?m)^version = "((\d+)\.(\d+)\.(\d+)(?:-rc\.\d+)?)"$', pyproject.read_text()
    )
    if not wheel_match:
        raise SystemExit("Python version not found")
    old_version = match.group(1)
    old_wheel_version = wheel_match.group(1)
    if "-rc." in old_version + old_wheel_version:
        if old_version != old_wheel_version:
            raise SystemExit(
                f"Release candidate versions differ: Cargo.toml {old_version}, pyproject {old_wheel_version}"
            )
        version = wheel_version = release_candidate(
            old_version, lambda candidate: published(candidate, candidate)
        )
    else:
        major, minor, patch = map(int, match.groups()[1:])
        wheel_major, wheel_minor, wheel_patch = map(int, wheel_match.groups()[1:])
        step = 0
        while True:
            version = f"{major}.{minor}.{patch + step}"
            wheel_version = f"{wheel_major}.{wheel_minor}.{wheel_patch + step}"
            if not published(version, wheel_version):
                break
            step += 1
    if version != old_version:
        cargo.write_text(
            cargo_text[: match.start(1)] + version + cargo_text[match.end(1) :]
        )
        text = pyproject.read_text()
        pattern = r'(?m)^version = "' + re.escape(old_wheel_version) + r'"$'
        text, count = re.subn(pattern, f'version = "{wheel_version}"', text)
        if count != 1:
            raise SystemExit("Python version not found")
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
