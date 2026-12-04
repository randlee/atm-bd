"""`atm-bd start` and `atm-bd stop` commands."""

from __future__ import annotations

import argparse
import importlib
import json
import sys
import tomllib
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from atm_bd_types import ErrorId, Finding, Hook, PhaseConfig, Refusal
from packaging.version import InvalidVersion, Version

from . import atm, phase
from .command import run as run_command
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


def _check_installed_version(beads_repo: Path, *, override: bool) -> None:
    if override:
        return
    path = beads_repo / ".atm-bd" / "installed.toml"
    try:
        with path.open("rb") as source:
            value = tomllib.load(source)
    except FileNotFoundError:
        # ADR-ABD-0006, Rand's open question: "what atm-bd start does in a repo with no installed record".
        return
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise _refusal(ErrorId.PHASE_CONFIG_INVALID, Hook.START, cause=f"cannot read {path}: {error}") from error
    section = value.get("atm-bd")
    installed = section.get("version") if isinstance(section, dict) else None
    if not isinstance(installed, str):
        raise _refusal(ErrorId.PHASE_CONFIG_INVALID, Hook.START, cause=f"{path} must contain [atm-bd] version")
    from . import __version__

    if __version__ is None:
        raise _refusal(
            ErrorId.ATM_BD_VERSION_MISMATCH,
            Hook.START,
            installed=installed,
            current="unknown",
        )
    try:
        if Version(installed) < Version(__version__):
            raise _refusal(
                ErrorId.ATM_BD_VERSION_MISMATCH,
                Hook.START,
                installed=installed,
                current=__version__,
            )
    except InvalidVersion as error:
        raise _refusal(ErrorId.PHASE_CONFIG_INVALID, Hook.START, cause=f"invalid version in {path}: {error}") from error


def _validate_beads(beads_repo: Path, phase_name: str) -> Refusal | None:
    try:
        result = run_command(["bd", "list", "--json"], cwd=beads_repo, phase=phase_name)
        if isinstance(result, Refusal):
            return Refusal(ErrorId.PHASE_BEADS_INVALID, phase=phase_name)
        if result.returncode:
            return Refusal(ErrorId.PHASE_BEADS_INVALID, phase=phase_name)
        rows = json.loads(result.stdout)
        if not isinstance(rows, list):
            raise TypeError("bd list --json did not return an array")
    except (OSError, UnicodeError, json.JSONDecodeError, TypeError):
        return Refusal(ErrorId.PHASE_BEADS_INVALID, phase=phase_name)
    return None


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


def start(phase_name: str, *, cwd: Path | None = None, override: bool = False) -> None:
    beads_repo = (Path.cwd() if cwd is None else cwd).resolve()
    config = phase.load(beads_repo, phase_name)
    if isinstance(config, Refusal):
        raise CommandFailure(config.message(Hook.START))
    _check_installed_version(beads_repo, override=override)
    try:
        refusal = atm.validate_phase(config)
    except Exception as error:
        raise _refusal(ErrorId.PHASE_CONFIG_INVALID, Hook.START, cause=str(error)) from error
    if refusal is not None:
        raise CommandFailure(refusal.message(Hook.START))
    beads_refusal = _validate_beads(beads_repo, phase_name)
    if beads_refusal is not None:
        raise CommandFailure(beads_refusal.message(Hook.START))
    loaded = _load_profile(config, beads_repo)
    try:
        findings = loaded.profile.validate(loaded.context)
    except Exception as error:
        raise _refusal(ErrorId.PLUGIN_FINDINGS, Hook.START) from error
    if not isinstance(findings, list) or any(not isinstance(item, Finding) for item in findings):
        raise _refusal(ErrorId.PLUGIN_FINDINGS, Hook.START)
    if any(finding.blocking for finding in findings):
        raise _refusal(ErrorId.PLUGIN_FINDINGS, Hook.START)
    registration_started = False
    try:
        loaded.profile.start(loaded.context)
        registration_started = True
        refusal = atm.register_phase(config, beads_repo)
        if refusal is not None:
            raise CommandFailure(refusal.message(Hook.START))
    except Exception:
        try:
            if registration_started:
                atm.disable_phase(config.team, config.phase, beads_repo)
        finally:
            loaded.profile.stop(loaded.context)
        raise


def stop(phase_name: str, *, cwd: Path | None = None) -> None:
    beads_repo = (Path.cwd() if cwd is None else cwd).resolve()
    config = phase.load(beads_repo, phase_name)
    if isinstance(config, Refusal):
        raise CommandFailure(config.message(Hook.STOP))
    refusal = atm.disable_phase(config.team, config.phase, beads_repo)
    if refusal is not None:
        raise CommandFailure(refusal.message(Hook.STOP))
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
