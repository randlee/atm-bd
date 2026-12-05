"""`atm-bd start` and `atm-bd stop` commands."""

from __future__ import annotations

import argparse
import importlib
import json
import os
import shlex
import sys
import tomllib
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from atm_bd_types import ErrorId, Finding, Hook, PhaseConfig, Refusal
from packaging.version import InvalidVersion, Version

from . import START_STOP_COMMAND_TIMEOUT_SECONDS, atm, instructions, phase, plugins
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


def _plugin_install_name(config: PhaseConfig) -> str:
    """Return a registered install name for the phase profile when it is known."""
    try:
        available = plugins.registry()
    except Exception:  # noqa: BLE001 - retain the placeholder if plugin discovery fails.
        return "<plugin>"
    package = config.plugin.profile.package
    for candidate in (package, package.replace("_", "-")):
        if candidate in available:
            return candidate
    return "<plugin>"


def _check_installed_version(beads_repo: Path, *, override: bool, plugin_name: str = "<plugin>") -> None:
    if override:
        return
    path = beads_repo / ".atm-bd" / "installed.toml"
    value = None
    record_exists = False
    try:
        with path.open("rb") as source:
            value = tomllib.load(source)
            record_exists = True
    except FileNotFoundError:
        pass
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise _refusal(ErrorId.PHASE_CONFIG_INVALID, Hook.START, cause=f"cannot read {path}: {error}") from error
    section = value.get("atm-bd") if isinstance(value, dict) else None
    installed = section.get("version") if isinstance(section, dict) else None
    if record_exists and not isinstance(installed, str):
        raise _refusal(ErrorId.PHASE_CONFIG_INVALID, Hook.START, cause=f"{path} must contain [atm-bd] version")
    from . import __version__

    install_context = {
        "plugin": plugin_name,
        "repo": shlex.quote(str(beads_repo.resolve())),
    }

    if installed is None:
        raise _refusal(
            ErrorId.ATM_BD_VERSION_MISMATCH,
            Hook.START,
            installed="missing",
            current=__version__ or "unknown",
            **install_context,
        )
    if __version__ is None:
        raise _refusal(
            ErrorId.ATM_BD_VERSION_MISMATCH,
            Hook.START,
            installed=installed,
            current="unknown",
            **install_context,
        )
    try:
        if Version(installed) < Version(__version__):
            raise _refusal(
                ErrorId.ATM_BD_VERSION_MISMATCH,
                Hook.START,
                installed=installed,
                current=__version__,
                **install_context,
            )
    except InvalidVersion as error:
        raise _refusal(ErrorId.PHASE_CONFIG_INVALID, Hook.START, cause=f"invalid version in {path}: {error}") from error


def _record_installed_python(beads_repo: Path) -> tuple[bytes, bytes | None]:
    record = beads_repo / ".atm-bd" / "installed.toml"
    interpreter_file = record.parent / "python"
    try:
        previous = record.read_bytes()
        try:
            previous_interpreter = interpreter_file.read_bytes()
        except FileNotFoundError:
            previous_interpreter = None
    except OSError as error:
        cause = f"cannot read the installed atm-bd record: {error}; remedy: run `atm-bd install`"
        raise _refusal(ErrorId.PHASE_CONFIG_INVALID, Hook.START, cause=cause) from error
    try:
        plugins.record_python(beads_repo)
    except (OSError, ValueError, TypeError) as error:
        try:
            record.write_bytes(previous)
            if previous_interpreter is None:
                interpreter_file.unlink(missing_ok=True)
            else:
                interpreter_file.write_bytes(previous_interpreter)
        except OSError as restore_error:
            error = RuntimeError(f"{error}; restoring installed record failed: {restore_error}")
        cause = f"cannot record the atm-bd interpreter: {error}; remedy: run `atm-bd install`"
        raise _refusal(ErrorId.PHASE_CONFIG_INVALID, Hook.START, cause=cause) from error
    return previous, previous_interpreter


def _validate_beads(beads_repo: Path, phase_name: str) -> Refusal | None:
    try:
        result = run_command(
            ["bd", "list", "--json"],
            cwd=beads_repo,
            phase=phase_name,
            error_id=ErrorId.PHASE_BEADS_INVALID,
            timeout=START_STOP_COMMAND_TIMEOUT_SECONDS,
        )
        if isinstance(result, Refusal):
            return result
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


def _profile_roster_findings(config: PhaseConfig, roster: dict[str, str] | None) -> list[Finding]:
    """Check profile role requirements and planned holders against one ATM roster read."""
    plugin_name = _plugin_install_name(config)
    try:
        roles = plugins.role_table(plugin_name) if plugin_name != "<plugin>" else {}
    except plugins.RoleManifestError as error:
        manifest = error.manifest
        return [
            Finding(
                f"ROSTER_ROLE_TABLE_UNAVAILABLE: {manifest} could not be read: {error.reason}. "
                f"Fix or restore {manifest}, then retry atm-bd start.",
                False,
            )
        ]
    except Exception as error:  # noqa: BLE001 - a broken profile manifest is a warning, not a refusal.
        manifest = plugins.role_manifest_path(plugin_name)
        return [
            Finding(
                f"ROSTER_ROLE_TABLE_UNAVAILABLE: {manifest} could not be read: {error}. "
                f"Fix or restore {manifest}, then retry atm-bd start.",
                False,
            )
        ]

    if roster is None:
        return []

    architect = config.plugin.settings.get("architect")
    planned: dict[str, str | None] = {"lead": config.phase_lead}
    if isinstance(architect, str) and architect:
        planned["architect"] = architect
    return atm.validate_roster(config.team, roster, roles, planned)


def start(phase_name: str, *, cwd: Path | None = None, override: bool = False) -> None:
    beads_repo = (Path.cwd() if cwd is None else cwd).resolve()
    config = phase.load(beads_repo, phase_name)
    if isinstance(config, Refusal):
        raise CommandFailure(config.message(Hook.START))
    caller = os.environ.get("ATM_IDENTITY", "")
    if caller not in (config.phase_lead, f"{config.phase_lead}@{config.team}"):
        message = Refusal(ErrorId.REQUEST_INVALID, field="caller").message(Hook.START)
        raise CommandFailure(f"{message} Run atm-bd start as {config.phase_lead}.")
    roster_result = atm.read_team_roles(config.team, config.phase, beads_repo, identity=config.phase_lead)
    roster = None if isinstance(roster_result, Refusal) else roster_result
    roster_read_finding = None
    if isinstance(roster_result, Refusal):
        refusal = cast(Refusal, roster_result)
        roster_read_finding = Finding(f"roster check skipped: {refusal.message()}", False)
    phase_lead_finding = atm.validate_phase_lead(config, beads_repo, roster) if roster is not None else None
    if phase_lead_finding is not None and phase_lead_finding.id != ErrorId.PHASE_LEAD_NOT_ON_TEAM:
        raise CommandFailure(phase_lead_finding.message(Hook.START))
    _check_installed_version(
        beads_repo,
        override=override,
        plugin_name=_plugin_install_name(config),
    )
    refusal = atm.validate_phase(config, beads_repo)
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
    roster_findings = _profile_roster_findings(config, roster)
    if roster_read_finding is not None:
        findings.append(roster_read_finding)
    findings.extend(roster_findings)
    for finding in findings:
        print(f"Finding {finding.id} (blocking={str(finding.blocking).lower()})", file=sys.stderr)
    if phase_lead_finding is not None:
        print(f"Finding {phase_lead_finding.message(Hook.START)} (blocking=false)", file=sys.stderr)
    if any(finding.blocking for finding in findings):
        raise _refusal(ErrorId.PLUGIN_FINDINGS, Hook.START)
    registration_started = False
    previous_installed_record = None
    try:
        loaded.profile.start(loaded.context)
        previous_installed_record = _record_installed_python(beads_repo)
        registration_started = True
        refusal = atm.register_phase(config, beads_repo)
        if refusal is not None:
            raise CommandFailure(refusal.message(Hook.START))
    except Exception as error:
        try:
            if registration_started:
                rollback_refusal = atm.disable_phase(config.team, config.phase, beads_repo)
                if rollback_refusal is not None:
                    raise CommandFailure(f"{error}\nRollback failed: {rollback_refusal.message(Hook.START)}") from error
        finally:
            if previous_installed_record is not None:
                record = beads_repo / ".atm-bd" / "installed.toml"
                record.write_bytes(previous_installed_record[0])
                interpreter_file = record.parent / "python"
                if previous_installed_record[1] is None:
                    interpreter_file.unlink(missing_ok=True)
                else:
                    interpreter_file.write_bytes(previous_installed_record[1])
            loaded.profile.stop(loaded.context)
        raise


def stop(phase_name: str, *, cwd: Path | None = None) -> None:
    beads_repo = (Path.cwd() if cwd is None else cwd).resolve()
    identity = phase.load_identity_for_stop(beads_repo, phase_name)
    if not isinstance(identity, tuple):
        raise CommandFailure(identity.message(Hook.STOP))
    phase_name, team = identity
    refusal = atm.disable_phase(team, phase_name, beads_repo)
    if refusal is not None:
        raise CommandFailure(refusal.message(Hook.STOP))
    config = phase.load(beads_repo, phase_name, allow_missing_phase_lead=True)
    if isinstance(config, Refusal):
        print(config.message(Hook.START), file=sys.stderr)
        return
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
    install_parser = commands.add_parser("install")
    install_parser.add_argument("plugin")
    install_parser.add_argument("--repo", type=Path, default=Path.cwd())
    install_parser.add_argument("--rust", action="store_true")
    install_parser.add_argument("--ref")
    instructions_parser = commands.add_parser("instructions")
    instructions_parser.add_argument("--identity")
    session_parser = commands.add_parser("session-start")
    session_parser.add_argument("--harness", choices=("claude", "codex", "cursor"), required=True)
    hooks_parser = commands.add_parser("install-hooks")
    hooks_parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "start":
            start(args.phase, override=args.override)
        elif args.command == "stop":
            stop(args.phase)
        elif args.command == "install-hooks":
            from .session_start.install import install

            install(Path.home(), dry_run=args.dry_run)
        elif args.command == "session-start":
            from .session_start.runner import run

            try:
                data = json.load(sys.stdin)
            except (ValueError, OSError):
                data = {}
            print(json.dumps(run(args.harness, data if isinstance(data, dict) else {})))
        elif args.command == "instructions":
            for line in instructions.resolve(Path.cwd(), args.identity):
                print(line)
        else:
            plugins.install(args.plugin, args.repo, rust=args.rust, ref=args.ref)
    except Exception as error:  # noqa: BLE001 - CLI failures are standard text errors with nonzero status.
        print(str(error), file=sys.stderr)
        return 1
    return 0
