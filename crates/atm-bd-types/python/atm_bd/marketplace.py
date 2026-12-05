"""Fetch and validate language assets from the synaptic-canvas marketplace."""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

import yaml
from atm_bd_types import ErrorId, Refusal

URL = "https://github.com/randlee/synaptic-canvas.git"
LANGUAGES = {"rust": "sc-rust"}


class MarketplaceError(ValueError):
    """Typed and actionable marketplace installation failure."""

    def __init__(self, id: ErrorId, reason: str, remedy: str) -> None:
        self.refusal = Refusal(id, reason=reason)
        super().__init__(f"{self.refusal.message()}. {remedy}")


@dataclass(frozen=True)
class Package:
    language: str
    name: str
    version: str
    url: str
    sha: str
    ref: str
    root: Path
    files: tuple[str, ...]


class _RefNotFound(OSError):
    """Git reached the remote but could not resolve the requested ref."""


def _git(args: list[str], cwd: Path | None = None) -> str:
    result = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=120, check=False)
    if result.returncode:
        reason = (result.stderr or result.stdout).strip() or f"git exited {result.returncode}"
        if re.search(r"remote branch .* not found|couldn.t find remote ref|not our ref", reason, re.IGNORECASE):
            raise _RefNotFound(reason)
        raise OSError(reason)
    return result.stdout.strip()


def _clone(url: str, ref: str, name: str, cache: Path) -> tuple[Path, str]:
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="fetch-", dir=cache) as temporary:
        path = Path(temporary) / "checkout"
        args = ["clone", "--depth", "1", "--filter=blob:none", "--sparse"]
        is_sha = re.fullmatch(r"[0-9a-fA-F]{40}", ref) is not None
        if not is_sha:
            args.extend(["--branch", ref])
        else:
            args.append("--no-checkout")
        _git([*args, "--", url, str(path)])
        if is_sha:
            _git(["fetch", "--depth", "1", "--filter=blob:none", "origin", ref], path)
            _git(["checkout", "--detach", "FETCH_HEAD"], path)
        _git(["sparse-checkout", "set", f"packages/{name}", ".claude-plugin"], path)
        sha = _git(["rev-parse", "HEAD"], path)
        if not re.fullmatch(r"[0-9a-f]{40}", sha):
            raise OSError("git did not return a commit SHA")
        destination = cache / sha
        if not destination.exists():
            os.rename(path, destination)
        return destination, sha


def _valid_file(root: Path, relative: str) -> Path:
    path = PurePosixPath(relative)
    if path.is_absolute() or not path.parts or ".." in path.parts or "\\" in relative:
        raise ValueError(f"artifacts contains unsafe path {relative!r}")
    target = root.joinpath(*path.parts)
    if not target.resolve().is_relative_to(root.resolve()) or not target.is_file():
        raise ValueError(f"artifacts file {relative!r} is missing or outside the package")
    return target


def _manifest(checkout: Path, name: str) -> tuple[str, Path, tuple[str, ...]]:
    try:
        market = json.loads((checkout / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
        plugins = market["plugins"]
        matches = [plugin for plugin in plugins if isinstance(plugin, dict) and plugin.get("name") == name]
        if len(matches) != 1 or matches[0].get("source") != f"./packages/{name}":
            raise ValueError(f"marketplace plugins.{name}.source must be ./packages/{name}")
        root = checkout / "packages" / name
        data = yaml.safe_load((root / "manifest.yaml").read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("name") != name:
            raise ValueError(f"manifest name must be {name}")
        version = data.get("version")
        if not isinstance(version, str) or not version:
            raise ValueError("manifest version must be a nonempty string")
        artifacts = data.get("artifacts")
        if not isinstance(artifacts, dict):
            raise TypeError("manifest artifacts must be a mapping")
        files = []
        for kind in ("skills", "agents", "assets"):
            entries = artifacts.get(kind, [])
            if not isinstance(entries, list) or any(not isinstance(item, str) for item in entries):
                raise ValueError(f"manifest artifacts.{kind} must be a list of paths")
            for relative in entries:
                if not relative.startswith(f"{kind}/"):
                    raise ValueError(f"manifest artifacts.{kind} must stay under {kind}/")
                _valid_file(root, relative)
                files.append(relative)
        if not files:
            raise ValueError("manifest artifacts must contain at least one file")
        return version, root, tuple(sorted(set(files)))
    except (OSError, UnicodeError, ValueError, TypeError, KeyError, yaml.YAMLError) as error:
        raise MarketplaceError(
            ErrorId.MARKETPLACE_INVALID, str(error), "Fix the marketplace package manifest and retry."
        ) from error


def fetch(language: str, requested_ref: str | None, previous: dict[str, Any]) -> Package:
    name = LANGUAGES.get(language)
    if name is None:
        raise MarketplaceError(
            ErrorId.LANGUAGE_UNAVAILABLE,
            f"No marketplace package maps to language {language!r}",
            "Remove the language declaration or use a supported language and retry.",
        )
    ref = requested_ref or "main"
    cache = Path.home() / ".cache/atm-bd/marketplace"
    try:
        checkout, sha = _clone(URL, ref, name, cache)
    except _RefNotFound as error:
        raise MarketplaceError(
            ErrorId.MARKETPLACE_UNAVAILABLE, f"ref {ref!r} not found in {URL}", "Check the ref and retry."
        ) from error
    except (OSError, subprocess.SubprocessError) as error:
        previous_sha = previous.get("sha")
        cached_ref = (
            requested_ref if isinstance(requested_ref, str) and re.fullmatch(r"[0-9a-f]{40}", requested_ref) else None
        )
        if (
            cached_ref is None
            and isinstance(previous_sha, str)
            and re.fullmatch(r"[0-9a-f]{40}", previous_sha)
            and (requested_ref is None or requested_ref in {previous_sha, previous.get("ref")})
        ):
            cached_ref = previous_sha
        checkout = cache / cached_ref if cached_ref else cache / "missing"
        if not cached_ref or not checkout.is_dir():
            raise MarketplaceError(
                ErrorId.MARKETPLACE_UNAVAILABLE,
                f"Cannot fetch {name} at {ref}: {error}",
                "Check network and authentication, or pass --ref for an already cached commit and retry.",
            ) from error
        sha = cached_ref
        print(f"Marketplace offline: using cached {name} at {sha}")
    version, root, files = _manifest(checkout, name)
    return Package(language, name, version, URL, sha, ref, root, files)
