"""`atm-bd lint [--profile NAME]`: an installed repo against `.atm-bd/installed.toml` (hxd-0gcy, Rand 12-11)."""

import re
import tomllib
from pathlib import Path

import sc_compose

from .plugins import HARNESS_DIRS, _is_policy, _sha256

REF = re.compile(r"(?<![\w/:.@$-])((?:\.{1,2}/|[\w.-]+/)*\w[\w.-]*\.(?:j2|md|py|sh|toml|ya?ml))(?![\w/])")


def lint(repo: Path, profile: str | None = None) -> list[str]:
    section = tomllib.loads((repo / ".atm-bd/installed.toml").read_text())["atm-bd"]
    plugins = section.get("plugins", {})
    if profile and profile not in plugins:
        return [f".atm-bd/installed.toml: profile {profile} is not installed. Fix: atm-bd install {profile}"]
    out, owners, names = (
        [],
        {},
        {p.name for root in (*HARNESS_DIRS, ".atm-bd") for p in (repo / root).rglob("*") if p.is_file()},
    )
    for name, entry in plugins.items():
        hashes = entry.get("sha256", {})
        for rel, want in hashes.items():
            parts = Path(rel).parts
            if len(parts) > 3 and parts[0] in HARNESS_DIRS and parts[1:3] == ("skills", name):
                owners.setdefault((parts[0], *parts[3:]), set()).add(name)
            elif len(parts) > 2 and parts[0] == ".atm-bd":
                owners.setdefault((".atm-bd", *parts[2:]), set()).add(name if parts[1] == name else f"base {parts[1]}")
            path = repo / rel
            if profile not in (None, name):
                continue
            if not path.is_file():
                out.append(f"{rel}: recorded by {name} but missing. Fix: atm-bd install {name}")
                continue
            if not _is_policy(path) and not rel.endswith("/agents/registry.yaml") and _sha256(path) != want:
                out.append(f"{rel}: edited since the {name} install. Fix: change the profile source, reinstall {name}")
            text = path.read_text(errors="replace")
            text = sc_compose.parse_template_document(text).body if path.suffix == ".j2" else text
            for ref in sorted(set(REF.findall(text))):
                exists = (repo / ".atm-bd" / name / ref).exists() or any(
                    (d / ref).exists() for d in (path.parent, *path.parent.parents) if repo in (d, *d.parents)
                )
                if not exists and ("/" in ref or ref not in names):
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
    for (h, *path), n in owners.items():
        if len(n) > 1 and (profile is None or profile in n or any(x.startswith("base ") for x in n)):
            if h == ".atm-bd":
                out.append(f"{'/'.join(path)}: provided by {', '.join(sorted(n))}")
            else:
                out.append(
                    f"{h}/skills: the same file is installed by {', '.join(sorted(n))}. Fix: install it once under {h}/skills/atm-beads/"
                )
    return out
