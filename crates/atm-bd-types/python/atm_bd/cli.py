"""`atm-bd start` and `atm-bd stop` commands."""

from __future__ import annotations

import argparse
import importlib
import json
import os
import re
import subprocess
import sys
import tomllib
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from atm_bd_types import ErrorId, Finding, Hook, PhaseConfig, Refusal, load_phase_config
from packaging.version import InvalidVersion, Version

from . import atm, phase
from .profile import PhaseContext, PhaseProfile


@dataclass(frozen=True)
class _Loaded:
    config: PhaseConfig
    profile: PhaseProfile
    context: PhaseContext


class CommandFailure(RuntimeError):
    """A standard refusal rendered for the atm-bd command surface."""


def _refusal(id: ErrorId, hook: Hook, **context: str) -> CommandFailure:
    return CommandFailure(Refusal(id, **context).message(hook))


def _phase_config(phase_name: str, beads_repo: Path, hook: Hook = Hook.START) -> tuple[PhaseConfig, Path]:
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", phase_name) or phase_name in {".", ".."}:
        raise _refusal(ErrorId.PHASE_CONFIG_INVALID, hook, cause="phase must be a single path component")
    path = beads_repo / ".atm-bd" / f"phase-{phase_name}.toml"
    config = load_phase_config(str(path))
    if isinstance(config, Refusal):
        raise CommandFailure(config.message(hook))
    if config.phase != phase_name:
        raise _refusal(ErrorId.PHASE_CONFIG_INVALID, hook, cause="phase field must match the phase filename")
    if not config.team:
        raise _refusal(ErrorId.PHASE_CONFIG_INVALID, hook, cause="team must be non-empty")
    return config, path


def _check_installed_version(beads_repo: Path, *, override: bool) -> None:
    if override:
        return
    path = beads_repo / ".atm-bd" / "installed.toml"
    try:
        with path.open("rb") as source:
            value = tomllib.load(source)
    except FileNotFoundError:
        return  # Repos installed before the record was introduced remain startable.
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise _refusal(ErrorId.PHASE_CONFIG_INVALID, Hook.START, cause=f"cannot read {path}: {error}") from error
    section = value.get("atm-bd")
    installed = section.get("version") if isinstance(section, dict) else None
    if not isinstance(installed, str):
        raise _refusal(ErrorId.PHASE_CONFIG_INVALID, Hook.START, cause=f"{path} must contain [atm-bd] version")
    try:
        from . import __version__

        if Version(installed) < Version(__version__):
            raise _refusal(
                ErrorId.ATM_BD_VERSION_MISMATCH,
                Hook.START,
                installed=installed,
                current=__version__,
            )
    except InvalidVersion as error:
        raise _refusal(ErrorId.PHASE_CONFIG_INVALID, Hook.START, cause=f"invalid version in {path}: {error}") from error


def _validate_beads(beads_repo: Path, phase_name: str) -> None:
    try:
        result = subprocess.run(["bd", "list", "--json"], cwd=beads_repo, check=True, capture_output=True, text=True)
        rows = json.loads(result.stdout)
        if not isinstance(rows, list):
            raise TypeError("bd list --json did not return an array")
    except (OSError, subprocess.CalledProcessError, UnicodeError, json.JSONDecodeError, TypeError) as error:
        raise _refusal(ErrorId.PHASE_BEADS_INVALID, Hook.START, phase=phase_name) from error


def _load_profile(config: PhaseConfig, beads_repo: Path) -> _Loaded:
    entry = config.plugin.profile
    try:
        module = importlib.import_module(entry.package)
        profile_class = getattr(module, entry.class_name)
        profile = profile_class()
        if any(not callable(getattr(profile, method, None)) for method in ("validate", "start", "stop")):
            raise TypeError("configured profile must implement validate, start and stop")
    except Exception as error:
        raise _refusal(ErrorId.PLUGIN_UNAVAILABLE, Hook.START) from error
    context = PhaseContext(
        config=config,
        plugin=config.plugin.settings,
        team=config.team,
        beads_repo=beads_repo,
        main_repo=phase.main_repo(config, beads_repo),
    )
    return _Loaded(config, profile, context)


def _report_findings(loaded: _Loaded, findings: list[Finding], cwd: Path) -> None:
    if not findings:
        return
    identity = os.environ.get("ATM_IDENTITY")
    if not identity:
        raise _refusal(ErrorId.PLUGIN_FINDINGS, Hook.START)
    for finding in findings:
        atm.send_report(
            loaded.config.team,
            identity,
            f"atm-bd start finding: {finding.id} (blocking={str(finding.blocking).lower()})",
            cwd,
        )
    if any(finding.blocking for finding in findings):
        raise _refusal(ErrorId.PLUGIN_FINDINGS, Hook.START)


def start(phase_name: str, *, cwd: Path | None = None, override: bool = False) -> None:
    beads_repo = (Path.cwd() if cwd is None else cwd).resolve()
    config, _ = _phase_config(phase_name, beads_repo)
    _check_installed_version(beads_repo, override=override)
    try:
        atm.validate_phase(config)
    except Exception as error:
        raise _refusal(ErrorId.PHASE_CONFIG_INVALID, Hook.START, cause=str(error)) from error
    _validate_beads(beads_repo, phase_name)
    loaded = _load_profile(config, beads_repo)
    try:
        findings = loaded.profile.validate(loaded.context)
    except Exception as error:
        raise _refusal(ErrorId.PLUGIN_FINDINGS, Hook.START) from error
    if not isinstance(findings, list) or any(not isinstance(item, Finding) for item in findings):
        raise _refusal(ErrorId.PLUGIN_FINDINGS, Hook.START)
    _report_findings(loaded, findings, beads_repo)
    registration_started = False
    try:
        loaded.profile.start(loaded.context)
        registration_started = True
        atm.register_phase(config, beads_repo)
    except Exception:
        try:
            if registration_started:
                atm.disable_phase(config.team, config.phase, beads_repo)
        finally:
            loaded.profile.stop(loaded.context)
        raise


def stop(phase_name: str, *, cwd: Path | None = None) -> None:
    beads_repo = (Path.cwd() if cwd is None else cwd).resolve()
    config, _ = _phase_config(phase_name, beads_repo, Hook.STOP)
    atm.disable_phase(config.team, config.phase, beads_repo)
    loaded = _load_profile(config, beads_repo)
    loaded.profile.stop(loaded.context)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="atm-bd")
    commands = parser.add_subparsers(dest="command", required=True)
    start_parser = commands.add_parser("start")
    start_parser.add_argument("--phase", required=True)
    start_parser.add_argument("--override", action="store_true")
    stop_parser = commands.add_parser("stop")
    stop_parser.add_argument("--phase", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "start":
            start(args.phase, override=args.override)
        else:
            stop(args.phase)
    except Exception as error:  # noqa: BLE001 - CLI failures are standard text errors with nonzero status.
        print(str(error), file=sys.stderr)
        return 1
    return 0
