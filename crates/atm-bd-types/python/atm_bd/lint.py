"""Compare installed profile files to their selected wheel, and report path conflicts."""

import importlib.metadata
import runpy
import subprocess
import tempfile
import tomllib
from pathlib import Path

from . import plugins


def _assets(repo: Path, name: str) -> Path:
    selector = runpy.run_path(str(Path(__file__).parent / "skills/atm-beads/scripts/profile-python.py"))["selected"]
    python = selector(repo, name)
    script = (
        "import importlib, importlib.metadata as m, pathlib, sys; "
        "e=next(x for x in m.entry_points(group='atm_bd.plugins') if x.name==sys.argv[1]); "
        "print(pathlib.Path(importlib.import_module(e.value.partition(':')[0]).__file__).parent/'assets')"
    )
    result = subprocess.run([str(python), "-c", script, name], capture_output=True, text=True, check=False)
    if result.returncode:
        raise ValueError(f"PROFILE_ENVIRONMENT_INVALID: {name}: {result.stderr.strip()}; run atm-bd install {name}")
    return Path(result.stdout.strip())


def _inventory(root: Path, name: str) -> dict[str, Path]:
    sources = {}
    with tempfile.TemporaryDirectory(prefix="atm-bd-lint-") as temporary:
        repo = Path(temporary)

        def collect(source, destination, *_args):
            sources[destination.relative_to(repo).as_posix()] = source
            return destination

        plugins._copy_assets(root, repo, plugins._role_manifest(root, name), [], name, collect)
        manifest = tomllib.loads((root / "profile.toml").read_text(encoding="utf-8"))
        base = manifest.get("base")
        if base:
            plugins._copy_tree(root.parent / "bases" / base, repo / ".atm-bd" / base, repo, set(), collect)
    return sources


def lint(repo: Path, profile: str | None = None) -> list[str]:
    names = {
        path.parent.name
        for harness in plugins.HARNESS_DIRS
        for path in (repo / harness / "skills").glob("*/SKILL.md")
        if (repo / ".atm-bd" / path.parent.name).is_dir() and path.parent.name not in {"atm-beads", "plan-hardening"}
    }
    if profile and profile not in names:
        return [f"PROFILE_NOT_INSTALLED: {profile}; run atm-bd install {profile}"]
    out, owners = [], {}
    for name in sorted(names):
        try:
            root = _assets(repo, name)
            inventory = _inventory(root, name)
        except (OSError, ValueError, importlib.metadata.PackageNotFoundError) as error:
            out.append(str(error))
            continue
        for rel, source in inventory.items():
            parts = Path(rel).parts
            if len(parts) > 3 and parts[0] in plugins.HARNESS_DIRS and parts[1:3] == ("skills", name):
                key = (parts[0], *parts[3:])
            elif len(parts) > 2 and parts[0] == ".atm-bd":
                key = (".atm-bd", *parts[2:])
            else:
                key = tuple(parts)
            owner = f"base {parts[1]}" if len(parts) > 2 and parts[0] == ".atm-bd" and parts[1] != name else name
            owners.setdefault(key, set()).add(owner)
            if profile not in (None, name):
                continue
            target = repo / rel
            if not target.is_file():
                out.append(f"{rel}: missing from {name}; run atm-bd install {name}")
            elif target.read_bytes() != source.read_bytes():
                out.append(f"{rel}: differs from {name} wheel; run atm-bd install {name}")
    for key, providers in sorted(owners.items()):
        if len(providers) > 1 and (
            profile is None or profile in providers or any(p.startswith("base ") for p in providers)
        ):
            out.append(f"{'/'.join(key)}: provided by {', '.join(sorted(providers))}")
    return out
