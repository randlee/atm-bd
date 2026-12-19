#!/usr/bin/env python3
"""Find a pinned profile interpreter without importing packages in ATM's Python 3.8."""

import configparser
import os
import re
import subprocess
import sys
from pathlib import Path


# The primary checkout owning `path` from any worktree or subdirectory (ADR-ABD-0001).
def primary_root(path):
    command = ["git", "-C", str(path), "rev-parse", "--path-format=absolute", "--git-common-dir"]
    out = subprocess.run(command, check=False, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    if out.returncode or not out.stdout.strip().endswith("/.git"):
        raise ValueError(f"REPO_NOT_FOUND: {path} is not in a git checkout; run from it or pass an explicit path")
    return Path(out.stdout.strip()).parent


def selected(repo, profile=None):
    profile = profile or os.environ.get("ATM_BD_PROFILE")
    if not profile:
        names = []
        for skill in (repo / ".claude/skills").glob("*/SKILL.md"):
            name = skill.parent.name
            owner = repo / ".atm-bd" / name
            has_data = (owner / "roles").is_dir() or (owner / "formulas").is_dir()
            if owner.is_dir() and has_data:
                names.append(name)
        if len(names) != 1:
            raise ValueError("PROFILE_AMBIGUOUS: set ATM_BD_PROFILE=<profile> to select an installed profile")
        profile = names[0]
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", profile):
        raise ValueError("PROFILE_INVALID: set ATM_BD_PROFILE to an installed profile name")
    skill = repo / ".claude/skills" / profile / "SKILL.md"
    match = re.search(r"(?m)^version:\s*['\"]?([^\s'\"]+)", skill.read_text(encoding="utf-8"))
    if not match:
        raise ValueError(f"PROFILE_VERSION_INVALID: {skill} needs a version")
    version = match.group(1)
    if not re.fullmatch(r"[0-9A-Za-z.+!_-]+", version):
        raise ValueError(f"PROFILE_VERSION_INVALID: invalid version in {skill}")
    found = []
    for tree in ("venvs", "dogfood"):
        for env in (Path.home() / ".local/share/atm-bd" / tree).glob("*-" + version):
            for metadata in env.glob("lib/python*/site-packages/*.dist-info/entry_points.txt"):
                parser = configparser.ConfigParser()
                parser.read(str(metadata), encoding="utf-8")
                if parser.has_option("atm_bd.plugins", profile) and (env / "bin/python").is_file():
                    found.append(env / "bin/python")
    if len(found) != 1:
        raise ValueError(
            f"PROFILE_ENVIRONMENT_AMBIGUOUS: expected one {profile} {version} environment, found {len(found)}; run atm-bd install {profile} {version}"
        )
    return found[0]


if __name__ == "__main__":
    try:
        print(selected(primary_root(Path.cwd()), sys.argv[1] if len(sys.argv) > 1 else None))
    except (OSError, ValueError, configparser.Error) as error:
        print(str(error), file=sys.stderr)
        sys.exit(2)
