"""`atm-bd start` and `atm-bd stop` commands."""

from __future__ import annotations

import argparse
import json
import os
import shlex
import sys
import tomllib
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from atm_bd_types import ErrorId, Finding, Hook, PhaseConfig, PhaseContext, PhaseProfile, Refusal
from packaging.version import InvalidVersion, Version

from . import START_STOP_COMMAND_TIMEOUT_SECONDS, atm, instructions, phase, plugins
from .command import run as run_command


@dataclass(frozen=True)
class _Loaded:
    config: PhaseConfig
    profile: PhaseProfile
    context: PhaseContext


RESERVED_COMMANDS = frozenset({"doctor", "stack"})  # core names a profile may not take, beyond the mounted ones


class CommandFailure(RuntimeError):
    """A standard refusal rendered for the atm-bd command surface."""


def _refusal(id: ErrorId, hook: Hook, **context: str) -> CommandFailure:
    return CommandFailure(Refusal(id, **context).message(hook))


def _plugin_install_name(config: PhaseConfig) -> str:
    """Return a registered install name for the phase profile when it is known."""
    entry = config.plugin.profile
    for name, profile in plugins.profiles()[0].items():
        if (type(profile).__module__, type(profile).__name__) == (entry.package, entry.class_name):
            return name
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
        profile = plugins.load_profile(f"{entry.package}:{entry.class_name}")
    except plugins.ProfileUnavailable as error:
        raise CommandFailure(str(error)) from error
    context = PhaseContext(
        config=config,
        plugin=config.plugin.settings,
        team=config.team,
        beads_repo=beads_repo,
        main_repo=phase.main_repo(config, beads_repo),
    )
    return _Loaded(config, profile, context)


def _preflight(config: PhaseConfig, beads_repo: Path, phase_name: str, *, override: bool) -> _Loaded:
    """Every check `atm-bd verify` reports and `atm-bd start` requires, ending with the profile's validate()."""
    phase_lead_finding = atm.validate_phase_lead(config, beads_repo)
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
    for finding in findings:
        print(f"Finding {finding.id} (blocking={str(finding.blocking).lower()})", file=sys.stderr)
    if phase_lead_finding is not None:
        print(f"Finding {phase_lead_finding.message(Hook.START)} (blocking=false)", file=sys.stderr)
    if any(finding.blocking for finding in findings):
        raise _refusal(ErrorId.PLUGIN_FINDINGS, Hook.START)
    return loaded


def verify(phase_name: str, *, cwd: Path | None = None, override: bool = False) -> None:
    """Check the phase file, roster, install state and the profile's own validate() without starting anything."""
    beads_repo = (Path.cwd() if cwd is None else cwd).resolve()
    config = phase.load(beads_repo, phase_name)
    if isinstance(config, Refusal):
        raise CommandFailure(config.message(Hook.START))
    _preflight(config, beads_repo, phase_name, override=override)
    print(f"phase {phase_name}: valid")


def start(phase_name: str, *, cwd: Path | None = None, override: bool = False) -> None:
    beads_repo = (Path.cwd() if cwd is None else cwd).resolve()
    config = phase.load(beads_repo, phase_name)
    if isinstance(config, Refusal):
        raise CommandFailure(config.message(Hook.START))
    caller = os.environ.get("ATM_IDENTITY", "")
    if caller not in (config.phase_lead, f"{config.phase_lead}@{config.team}"):
        message = Refusal(ErrorId.REQUEST_INVALID, field="caller").message(Hook.START)
        raise CommandFailure(f"{message} Run atm-bd start as {config.phase_lead}.")
    loaded = _preflight(config, beads_repo, phase_name, override=override)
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


def _mount_profile_commands(commands) -> dict[str, tuple[str, PhaseProfile]]:
    """Add each installed profile's commands; a name already taken is skipped and named on stderr."""
    loaded, skipped = plugins.profiles()
    for error in skipped:
        print(f"warning: {error}", file=sys.stderr)
    mounted: dict[str, tuple[str, PhaseProfile]] = {}
    for plugin, profile in loaded.items():
        try:
            declared = list(profile.commands())
        except Exception as error:  # noqa: BLE001 - one broken profile must not hide the other commands.
            print(f"warning: {plugins.ProfileUnavailable(plugin, error)}", file=sys.stderr)
            continue
        for name, summary in declared:
            core = name in RESERVED_COMMANDS or (name in commands.choices and name not in mounted)
            owner = "atm-bd" if core else mounted.get(name, ("",))[0]
            if owner:
                reason = f"command {name!r} is already provided by {owner}; it is not mounted"
                refusal = Refusal(ErrorId.PLUGIN_UNAVAILABLE, plugin=plugin, reason=reason)
                print(f"warning: {refusal.message()} Rename the command in {plugin}.", file=sys.stderr)
                continue
            commands.add_parser(name, help=summary, add_help=False)
            mounted[name] = (plugin, profile)
    return mounted


def _run_profile_command(owner: tuple[str, PhaseProfile], name: str, argv: list[str]) -> int:
    plugin, profile = owner
    try:
        return int(profile.run_command(name, argv))
    except Exception as error:
        raise CommandFailure(
            f"{plugins.ProfileUnavailable(plugin, error).refusal.message()} "
            f"`atm-bd {name}` is provided by {plugin}; fix the error above or report it to that plugin."
        ) from error


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="atm-bd")
    commands = parser.add_subparsers(dest="command", required=True)
    start_parser = commands.add_parser("start")
    start_parser.add_argument("--phase", required=True)
    start_parser.add_argument("--override", action="store_true")
    verify_parser = commands.add_parser("verify", help="check a phase without starting it")
    verify_parser.add_argument("--phase", required=True)
    verify_parser.add_argument("--override", action="store_true")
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
    mounted = _mount_profile_commands(commands)
    words = list(sys.argv[1:] if argv is None else argv)
    try:
        if words and words[0] in mounted:  # the profile parses its own arguments, options included
            return _run_profile_command(mounted[words[0]], words[0], words[1:])
    except CommandFailure as error:
        print(error, file=sys.stderr)
        return 1
    args = parser.parse_args(words)
    try:
        if args.command == "start":
            start(args.phase, override=args.override)
        elif args.command == "verify":
            verify(args.phase, override=args.override)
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
