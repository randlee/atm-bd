"""`atm-bd lint [--profile NAME]`: an installed repo against `.atm-bd/installed.toml` (hxd-0gcy, Rand 12-11)."""

import re
import tomllib
from pathlib import Path

from .plugins import HARNESS_DIRS, _is_policy, _sha256

REF = re.compile(r"(?<![\w/:.@$-])((?:\.{1,2}/|[\w.-]+/)*\w[\w.-]*\.(?:j2|md|py|sh|toml|ya?ml))(?![\w/])")


def lint(repo: Path, profile: str | None = None) -> list[str]:
    """One `<path>: <problem>. Fix: <fix>` line per finding; none means the repo matches its manifest."""
    plugins = tomllib.loads((repo / ".atm-bd/installed.toml").read_text())["atm-bd"].get("plugins", {})
    if profile and profile not in plugins:
        return [f".atm-bd/installed.toml: profile {profile} is not installed. Fix: atm-bd install {profile}"]
    out, owners, names = [], {}, {p.name for h in HARNESS_DIRS for p in (repo / h).rglob("*") if p.is_file()}
    for name, entry in plugins.items():
        hashes = entry.get("sha256", {})
        for rel, want in hashes.items():
            owners.setdefault((rel.split("/")[0], want), set()).add(name)
            path = repo / rel
            if profile not in (None, name):
                continue
            if not path.is_file():
                out.append(f"{rel}: recorded by {name} but missing. Fix: atm-bd install {name}")
                continue
            if not _is_policy(path) and not rel.endswith("/agents/registry.yaml") and _sha256(path) != want:
                out.append(f"{rel}: edited since the {name} install. Fix: change the profile source, reinstall {name}")
            for ref in sorted(set(REF.findall(path.read_text(errors="replace")))):
                if not any(
                    (d / ref).exists() for d in (path.parent, *path.parent.parents) if repo in (d, *d.parents)
                ) and ("/" in ref or ref not in names):
                    out.append(f"{rel}: names {ref}, which is not in the repo. Fix: correct the path or install it")
        skills = (
            [p for h in HARNESS_DIRS for p in (repo / h / "skills" / name).rglob("*")]
            if profile in (None, name)
            else []
        )
        out += [
            f"{p.relative_to(repo)}: not recorded by {name}. Fix: delete it or add it to {name}"
            for p in sorted(skills)
            if p.is_file() and "__pycache__" not in p.parts and p.relative_to(repo).as_posix() not in hashes
        ]
    out += [
        f"{h}/skills: the same file is installed by {', '.join(sorted(n))}. Fix: install it once under {h}/skills/atm-beads/"
        for (h, _), n in owners.items()
        if len(n) > 1 and profile in (None, *n)
    ]
    return out + [
        ".beads/formulas: formulas outside the profile skills. Fix: install them under <harness>/skills/<profile>/formulas/"
    ] * any((repo / ".beads/formulas").glob("*"))
