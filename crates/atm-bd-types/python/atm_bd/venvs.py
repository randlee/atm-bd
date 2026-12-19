"""Version-specific profile environments and the repository's selected version."""
# REQ-ABD-0081: use the version-specific virtual environment named by the profile's SKILL.md version

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlparse

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
from packaging.version import Version

from .cron_errors import CommandFailure

# ADR-ABD-0001 and REQ-ABD-0081: the one owner of the primary checkout and the profile environment, loaded once
PROFILE_PYTHON = Path(__file__).parent / "skills/atm-beads/scripts/profile-python.py"
_owner = runpy.run_path(str(PROFILE_PYTHON))
repo_root, selected = _owner["repo_root"], _owner["selected"]


def distribution(profile: str):
    for entry in importlib.metadata.entry_points(group="atm_bd.plugins"):
        if entry.name == profile and entry.dist is not None:
            return entry.dist
    if profile == "atm-bd-lite":
        return importlib.metadata.distribution("atm-bd")
    raise CommandFailure(f"PROFILE_UNAVAILABLE: {profile} has no installed profile entry point")


def environment(dist: str, version: str, home: Path | None = None) -> Path:
    base = (home or Path.home()) / ".local/share/atm-bd"
    directory = "dogfood" if Version(version).is_prerelease else "venvs"
    return base / directory / f"{canonicalize_name(dist)}-{version}"


def _matches(python: Path, name: str, version: str) -> bool:
    try:
        result = subprocess.run(
            [
                str(python),
                "-Ic",
                "import importlib.metadata as m,sys; sys.exit(m.version(sys.argv[1]) != sys.argv[2])",
                name,
                version,
            ],
            capture_output=True,
            check=False,
        )
        return result.returncode == 0
    except OSError:
        return False


def skill_version(repo: Path, profile: str, *, allow_unversioned: bool = False) -> str | None:
    for harness in (".claude", ".codex", ".cursor"):
        path = repo / harness / "skills" / profile / "SKILL.md"
        if path.is_file():
            match = re.search(r"(?m)^version:\s*['\"]?([^\s'\"]+)", path.read_text(encoding="utf-8"))
            if not match and not allow_unversioned:
                raise CommandFailure(f"PROFILE_VERSION_INVALID: {path} has no version")
            return str(Version(match.group(1))) if match else None
    return None


def github_repo(dist) -> str:
    candidates = [dist.metadata.get("Home-page", "")]
    candidates += [
        value.partition(",")[2].strip()
        for value in dist.metadata.get_all("Project-URL", [])
        if value.partition(",")[0].strip().lower() == "homepage"
    ]
    for candidate in candidates:
        parsed = urlparse(candidate)
        if (
            parsed.scheme == "https"
            and parsed.netloc == "github.com"
            and re.fullmatch(r"/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/?", parsed.path)
        ):
            return parsed.path.strip("/").removesuffix(".git")
    raise CommandFailure(
        f"PROFILE_HOMEPAGE_INVALID: {dist.metadata['Name']} needs a GitHub Homepage in distribution metadata"
    )


def ensure(dist, version: str, *, wheel: Path | None = None, pyproject: Path | None = None) -> Path:
    name = dist.metadata["Name"]
    target = environment(name, version)
    python = target / "bin/python"
    if target.is_symlink():
        target.unlink()
    if python.is_file() and _matches(python, name, version):
        running = importlib.metadata.version("atm-bd")
        if not _matches(python, "atm-bd", running):
            subprocess.run([str(python), "-m", "ensurepip"], check=False)
            result = subprocess.run(
                [str(python), "-m", "pip", "install", str(wheel) if wheel else f"atm-bd=={running}"], check=False
            )
            if result.returncode:
                raise CommandFailure(
                    f"PROFILE_VERSION_UNAVAILABLE: pip exited {result.returncode}; pass the atm-bd wheel with --wheel <atm_bd-*.whl> (from the release assets or uv build), then retry atm-bd install <profile> {version}"
                )
        return python
    if target.exists():
        raise CommandFailure(
            f"PROFILE_ENVIRONMENT_INVALID: remove {target} and retry atm-bd install <profile> {version}"
        )
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([sys.executable, "-m", "venv", str(target)], check=True)
        if getattr(dist, "version", None) and Version(version) == Version(dist.version) and (wheel or pyproject):
            packages = [
                str(wheel)
                if wheel
                else str(pyproject.parent)
                if pyproject and canonicalize_name(name) == "atm-bd"
                else f"atm-bd=={importlib.metadata.version('atm-bd')}"
            ]
            if canonicalize_name(name) != "atm-bd":
                packages.append(str(pyproject.parent) if pyproject else f"{name}=={version}")
            subprocess.run([str(python), "-m", "pip", "install", *packages], check=True)
            return python
        install = subprocess.run([str(python), "-m", "pip", "install", f"{name}=={version}"], check=False)
        if install.returncode:
            repo = github_repo(dist)
            with tempfile.TemporaryDirectory(prefix="atm-bd-wheel-") as directory:
                download = [
                    "gh",
                    "release",
                    "download",
                    "--repo",
                    repo,
                    "--dir",
                    directory,
                    "--pattern",
                    "*.whl",
                    "--pattern",
                    "checksums.txt",
                ]
                for tag in (f"v{version}", f"prerelease/v{version}"):
                    result = subprocess.run([*download, tag], check=False)
                    if not result.returncode:
                        break
                else:
                    raise CommandFailure(f"no release wheels for {name} {version} in {repo}")
                wheels = sorted(Path(directory).glob("*.whl"))
                if not wheels:
                    raise CommandFailure(f"PROFILE_VERSION_UNAVAILABLE: no wheel for {name} {version} in {repo}")
                checksums = {}
                for line in (Path(directory) / "checksums.txt").read_text().splitlines():
                    digest, _, filename = line.partition(" ")
                    if filename:
                        checksums[filename.strip().lstrip("*")] = digest
                for asset in wheels:
                    if checksums.get(asset.name) != hashlib.sha256(asset.read_bytes()).hexdigest():
                        raise CommandFailure(f"PROFILE_WHEEL_INVALID: checksum missing or incorrect for {asset.name}")
                subprocess.run(
                    [str(python), "-m", "pip", "install", "--find-links", directory, f"{name}=={version}"],
                    check=True,
                )
        return python

    except Exception as error:
        shutil.rmtree(target, ignore_errors=True)
        raise CommandFailure(
            f"PROFILE_VERSION_UNAVAILABLE: {error}; run uv build, then retry atm-bd install <profile> {version} --wheel <path>"
        ) from error


def floor_warning(repo: Path, profile: str, dist) -> str | None:
    python = selected(repo, profile)  # REQ-ABD-0081: use the environment named by the profile version
    script = (
        "import importlib.metadata as m,json,sys; "
        "print(json.dumps([m.version('atm-bd'),m.requires(sys.argv[1]) or []]))"
    )
    result = subprocess.run(
        [str(python), "-Ic", script, dist.metadata["Name"]], capture_output=True, text=True, check=False
    )
    if result.returncode:
        raise CommandFailure(f"PROFILE_ENVIRONMENT_INVALID: {python}: {result.stderr.strip()}")
    current, requirements = json.loads(result.stdout)
    for raw in requirements:
        requirement = Requirement(raw)
        if (
            canonicalize_name(requirement.name) == "atm-bd"
            and (not requirement.marker or requirement.marker.evaluate())
            and Version(current) not in requirement.specifier
        ):
            return f"PROFILE_FLOOR_UNMET: atm-bd {current} does not satisfy {requirement}"
    return None
