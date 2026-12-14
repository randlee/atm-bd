"""Version-specific profile environments and the repository's selected version."""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import re
import runpy
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlparse

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name
from packaging.version import Version

from .cron_errors import CommandFailure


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


def interpreter(dist: str, version: str, home: Path | None = None) -> Path:
    return environment(dist, version, home) / "bin/python"


def _matches(python: Path, name: str, version: str) -> bool:
    try:
        result = subprocess.run(
            [
                str(python),
                "-c",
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


def latest_released(dist: str, home: Path | None = None) -> str:
    root = (home or Path.home()) / ".local/share/atm-bd/venvs"
    prefix = f"{canonicalize_name(dist)}-"
    versions = []
    for path in root.glob(f"{prefix}*"):
        try:
            version = Version(path.name[len(prefix) :])
            if (
                not version.is_prerelease
                and (path / "bin/python").is_file()
                and _matches(path / "bin/python", dist, str(version))
            ):
                versions.append(version)
        except ValueError:
            continue
    if not versions:
        raise CommandFailure(f"PROFILE_VERSION_UNAVAILABLE: no released {dist} environment; install a named version")
    return str(max(versions))


def use_running(dist) -> Path:
    """Make the running environment discoverable for a first local install."""
    version = str(Version(dist.version))
    name = canonicalize_name(dist.metadata["Name"])
    target = Path.home() / ".local/share/atm-bd/venvs" / f"{name}-{version}"
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_symlink() and not target.exists():
        raise CommandFailure(f"PROFILE_ENVIRONMENT_INVALID: broken link {target}; remove it and retry")
    if target.exists():
        if not _matches(target / "bin/python", name, version):
            raise CommandFailure(f"PROFILE_ENVIRONMENT_INVALID: {target} is not {name} {version}; fix it and retry")
    else:
        target.symlink_to(Path(sys.prefix).resolve(), target_is_directory=True)
        print(f"Using running environment {sys.prefix} for {name} {version}: {target}")
    return target / "bin/python"


def skill_version(repo: Path, profile: str) -> str | None:
    for harness in (".claude", ".codex", ".cursor"):
        path = repo / harness / "skills" / profile / "SKILL.md"
        if path.is_file():
            match = re.search(r"(?m)^version:\s*['\"]?([^\s'\"]+)", path.read_text(encoding="utf-8"))
            if not match:
                raise CommandFailure(f"PROFILE_VERSION_INVALID: {path} has no version")
            return str(Version(match.group(1)))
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


def ensure(dist, version: str) -> Path:
    name = dist.metadata["Name"]
    target = environment(name, version)
    python = target / "bin/python"
    if python.is_file() and _matches(python, name, version):
        return python
    target.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, "-m", "venv", str(target)], check=True)
    install = subprocess.run([str(python), "-m", "pip", "install", f"{name}=={version}"], check=False)
    if install.returncode:
        repo = github_repo(dist)
        with tempfile.TemporaryDirectory(prefix="atm-bd-wheel-") as directory:
            subprocess.run(
                ["gh", "release", "download", f"v{version}", "--repo", repo, "--pattern", "*.whl", "--dir", directory],
                check=True,
            )
            subprocess.run(
                [
                    "gh",
                    "release",
                    "download",
                    f"v{version}",
                    "--repo",
                    repo,
                    "--pattern",
                    "checksums.txt",
                    "--dir",
                    directory,
                ],
                check=True,
            )
            wheels = sorted(Path(directory).glob("*.whl"))
            if not wheels:
                raise CommandFailure(f"PROFILE_VERSION_UNAVAILABLE: no wheel for {name} {version} in {repo}")
            checksums = {}
            for line in (Path(directory) / "checksums.txt").read_text().splitlines():
                digest, _, filename = line.partition(" ")
                if filename:
                    checksums[filename.strip().lstrip("*")] = digest
            for wheel in wheels:
                if checksums.get(wheel.name) != hashlib.sha256(wheel.read_bytes()).hexdigest():
                    raise CommandFailure(f"PROFILE_WHEEL_INVALID: checksum missing or incorrect for {wheel.name}")
            subprocess.run(
                [str(python), "-m", "pip", "install", "--find-links", directory, f"{name}=={version}"],
                check=True,
            )
    (target / ".complete").touch()
    return python


def floor_warning(repo: Path, profile: str, dist) -> str | None:
    helper = Path(__file__).parent / "skills/atm-beads/scripts/profile-python.py"
    python = runpy.run_path(str(helper))["selected"](repo, profile)
    script = (
        "import importlib.metadata as m,json,sys; "
        "print(json.dumps([m.version('atm-bd'),m.requires(sys.argv[1]) or []]))"
    )
    result = subprocess.run(
        [str(python), "-c", script, dist.metadata["Name"]], capture_output=True, text=True, check=False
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
