#!/usr/bin/env python3
"""Select an unpublished version and push its prerelease tag."""

import argparse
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


def replace_version(text, pattern, version, label):
    updated, count = re.subn(
        pattern, lambda match: match.group(1) + version + match.group(2), text
    )
    if count != 1:
        raise SystemExit(f"{label} version not found exactly once")
    return updated


def bump_files(root, cargo_text, match, old_wheel_version, version, wheel_version):
    cargo_lock = root / "Cargo.lock"
    pyproject = root / "pyproject.toml"
    uv_lock = root / "uv.lock"
    skill = root / "python/atm_bd_lite/assets/skills/atm-bd-lite/SKILL.md"
    lite_profile = root / "python/atm_bd_lite/assets/profile.toml"
    old_version = ".".join(match.groups())
    package = lambda name, old: (
        rf'(?m)(^\[\[package\]\]\nname = "{re.escape(name)}"\nversion = "){re.escape(old)}("$)'
    )
    updated = {
        root / "Cargo.toml": cargo_text[: match.start(1)]
        + version
        + cargo_text[match.end(3) :],
        cargo_lock: replace_version(
            cargo_lock.read_text(),
            package("atm-bd-types", old_version),
            version,
            "Cargo.lock",
        ),
        pyproject: replace_version(
            pyproject.read_text(),
            rf'(?m)(^version = "){re.escape(old_wheel_version)}("$)',
            wheel_version,
            "Python",
        ),
        uv_lock: replace_version(
            uv_lock.read_text(),
            package("atm-bd", old_wheel_version),
            wheel_version,
            "uv.lock",
        ),
        skill: replace_version(
            skill.read_text(),
            rf"(?m)(^version: ){re.escape(old_wheel_version)}($)",
            wheel_version,
            "SKILL.md",
        ),
        lite_profile: replace_version(
            lite_profile.read_text(),
            rf'(?m)(^version = "){re.escape(old_wheel_version)}("$)',
            wheel_version,
            "atm-bd-lite assets/profile.toml",
        ),
    }
    for path, text in updated.items():
        path.write_text(text)
    return list(updated)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    root = Path(run("git", "rev-parse", "--show-toplevel"))
    cargo = root / "Cargo.toml"
    pyproject = root / "pyproject.toml"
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
    # The atm-bd wheel version (pyproject) differs from the crate version (Cargo.toml);
    # both advance by the same patch step.
    wheel_match = re.search(
        r'(?m)^version = "(\d+)\.(\d+)\.(\d+)"$', pyproject.read_text()
    )
    if not wheel_match:
        raise SystemExit("Python version not found")
    old_wheel_version = ".".join(wheel_match.groups())
    wheel_major, wheel_minor, wheel_patch = map(int, wheel_match.groups())
    start_patch = patch
    while True:
        version = f"{major}.{minor}.{patch}"
        wheel_version = (
            f"{wheel_major}.{wheel_minor}.{wheel_patch + patch - start_patch}"
        )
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
            and not registry_has(f"https://pypi.org/pypi/atm-bd/{wheel_version}/json")
        ):
            break
        patch += 1
    old_version = ".".join(match.groups())
    if version != old_version:
        paths = bump_files(
            root, cargo_text, match, old_wheel_version, version, wheel_version
        )
        run("git", "add", *(str(path) for path in paths))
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
