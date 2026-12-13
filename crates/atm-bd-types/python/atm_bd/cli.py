"""The atm-bd command line: each phase command loads the phase's profile and calls its method."""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import tomllib
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from atm_bd_types import ErrorId, Finding, Hook, PhaseConfig, Refusal, TaskState
from packaging.version import InvalidVersion, Version

from . import START_STOP_COMMAND_TIMEOUT_SECONDS, atm, instructions, phase, plugins, repo_config, transaction_compiler
from .bd import doctor as bd_doctor
from .bd import list_beads_by_id, list_phase_beads
from .command import run as run_command
from .cron_collect import collect_tasks
from .cron_errors import CronFailure
from .plan_checks import PlanChecks, graph_warnings
from .plan_graph import build_graph, export_graph, read_index
from .profile import CoreProfile, PhaseContext, PhaseProfile, context


@dataclass(frozen=True)
class _Loaded:
    config: PhaseConfig
    profile: PhaseProfile
    context: PhaseContext


class CommandFailure(RuntimeError):
    """A standard refusal rendered for the atm-bd command surface."""


def _refusal(id: ErrorId, hook: Hook, **context: str) -> CommandFailure:
    return CommandFailure(Refusal(id, **context).message(hook))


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

    versions = {"installed": installed or "missing", "current": __version__ or "unknown"}
    where = {"plugin": plugin_name, "repo": shlex.quote(str(beads_repo.resolve()))}
    mismatch = _refusal(ErrorId.ATM_BD_VERSION_MISMATCH, Hook.START, **versions, **where)
    if installed is None or __version__ is None:
        raise mismatch
    try:
        if Version(installed) < Version(__version__):
            raise mismatch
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


def _validate_beads(beads_repo: Path, phase_name: str) -> Refusal | list[dict]:
    try:
        result = list_phase_beads(
            phase_name,
            lambda args: run_command(
                ["bd", *args],
                cwd=beads_repo,
                phase=phase_name,
                error_id=ErrorId.PHASE_BEADS_INVALID,
                timeout=START_STOP_COMMAND_TIMEOUT_SECONDS,
            ),
        )
        if isinstance(result, Refusal):
            return result
        if result.returncode:
            return Refusal(ErrorId.PHASE_BEADS_INVALID, phase=phase_name)
        rows = json.loads(result.stdout)
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise TypeError("bd list --json did not return an array of beads")
    except (OSError, UnicodeError, json.JSONDecodeError, TypeError):
        return Refusal(ErrorId.PHASE_BEADS_INVALID, phase=phase_name)
    return rows


def _plan_beads(repo: Path, phase_name: str, initial: list[dict] | None = None) -> list[dict]:
    """Read one live snapshot with dependency and parent details."""

    def read(args):
        result = run_command(
            args,
            cwd=repo,
            phase=phase_name,
            error_id=ErrorId.PHASE_BEADS_INVALID,
            timeout=START_STOP_COMMAND_TIMEOUT_SECONDS,
        )
        if isinstance(result, Refusal) or result.returncode:
            raise ValueError(f"{' '.join(args[:2])} failed")
        rows = json.loads(result.stdout)
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise ValueError(f"{' '.join(args[:2])} returned invalid beads")
        return rows

    rows = list(initial) if initial is not None else list_phase_beads(phase_name, lambda args: read(["bd", *args]))
    known = {row["id"] for row in rows if isinstance(row.get("id"), str)}
    referenced = {dep.get("depends_on_id") or dep.get("id") for row in rows for dep in row.get("dependencies", [])}
    referenced.update(row.get("parent") for row in rows)
    missing = sorted(value for value in referenced if isinstance(value, str) and value and value not in known)
    if missing:
        rows += list_beads_by_id(missing, lambda args: read(["bd", *args]))
    return rows


def plan_export(phase_name: str, *, cwd: Path | None = None) -> None:
    """Export the console index and DAG from a single live bead snapshot."""
    config, repo = _config(phase_name, cwd)
    profile = _load_profile(config, repo).profile
    raw = phase._raw(repo / ".atm-bd" / f"phase-{phase_name}.toml")
    settings = dict(raw.get("plugin") or {})
    settings["root"] = raw.get("root") or settings.get("root")
    plan = raw.get("plan")
    if not isinstance(settings, dict) or not isinstance(settings.get("root"), str) or not isinstance(plan, str):
        raise CommandFailure("PHASE_CONFIG_INVALID: phase file needs root and plan")
    try:
        graph = build_graph(
            cast(str, settings["root"]), getattr(profile, "container_stage", "sprint"), _plan_beads(repo, phase_name)
        )
        index, dag = export_graph(repo, phase_name, plan, graph)
    except (OSError, TypeError, ValueError) as error:
        raise CommandFailure(f"PHASE_BEADS_INVALID: cannot export plan: {error}") from error
    print(f"Wrote {index} and {dag}")


def _load_profile(config: PhaseConfig, beads_repo: Path, argv: Sequence[str] = ()) -> _Loaded:
    """The profile the phase file names, and the context its methods get."""
    name = config.plugin.profile
    try:
        profile = plugins.resolve(name)
    except plugins.ProfileUnavailable as error:
        raise CommandFailure(str(error)) from error
    return _Loaded(config, profile, context(name, beads_repo, config, list(argv)))


def _config(phase_name: str, cwd: Path | None) -> tuple[PhaseConfig, Path]:
    beads_repo = (Path.cwd() if cwd is None else cwd).resolve()
    config = phase.load(beads_repo, phase_name)
    if isinstance(config, Refusal):
        raw = phase._raw(beads_repo / ".atm-bd" / f"phase-{phase_name}.toml")
        plugin = raw.get("plugin")
        if raw and (not isinstance(plugin, dict) or not plugin.get("profile")):
            raise CommandFailure(
                f"{config.message(Hook.START)} Set [plugin].profile to an installed profile: {', '.join(sorted(plugins.specs())) or 'none'}."
            )
        raise CommandFailure(config.message(Hook.START))
    return config, beads_repo


def _load(phase_name: str, cwd: Path | None, argv: Sequence[str] = ()) -> _Loaded:
    return _load_profile(*_config(phase_name, cwd), argv)


def _run(commands: list[list[str]], loaded: _Loaded, hook: Hook) -> None:
    refusal = atm.run_commands(commands, loaded.config.team, loaded.config.phase, loaded.context.beads_repo)
    if refusal is not None:
        raise CommandFailure(refusal.message(hook))


def _addressed(text: str, config: PhaseConfig | None, command: str) -> str:
    """A remedy that names the command actually run, addressed to the phase file's phase-lead."""
    text = text.replace("atm-bd start", f"atm-bd {command}").replace("retry start", f"retry atm-bd {command}")
    if config is None:
        return text
    if os.environ.get("ATM_IDENTITY") == config.phase_lead:  # the phase file's phase-lead runs it
        return f"{text} You are the phase-lead: fix the errors immediately."
    ask = f'"Run atm-bd verify --phase {config.phase} and fix issues immediately"'  # Rand's words
    return f"{text} The phase-lead must be notified: atm send {config.phase_lead}@{config.team} {ask}"


def _preflight(loaded: _Loaded, *, override: bool, command: str, report: list | None = None) -> None:
    """What `atm-bd verify` reports and `atm-bd start` requires, ending with the profile's validate().

    Each finding, as its typed error and remedy, goes to stderr, and to `report` as (text, blocking)."""
    lines: list[tuple[str, bool]] = [] if report is None else report
    config, beads_repo = loaded.config, loaded.context.beads_repo
    try:
        phase_lead_finding = atm.validate_phase_lead(config, beads_repo)
        if phase_lead_finding is not None and phase_lead_finding.id != ErrorId.PHASE_LEAD_NOT_ON_TEAM:
            raise CommandFailure(phase_lead_finding.message(Hook.START))
        _check_installed_version(beads_repo, override=override, plugin_name=config.plugin.profile)
        bead_rows = _validate_beads(beads_repo, config.phase)
        if isinstance(bead_rows, Refusal):
            raise CommandFailure(bead_rows.message(Hook.START))
        phase_data = phase._raw(beads_repo / ".atm-bd" / f"phase-{config.phase}.toml")
        settings = phase_data.get("plugin", {})
        if isinstance(settings, dict) and phase_data.get("root"):
            settings = {**settings, "root": phase_data["root"]}
        if isinstance(settings, dict) and settings.get("root"):
            try:
                rows = _plan_beads(beads_repo, config.phase, bead_rows)
                members = atm._members(config.team, config.phase, beads_repo, None, None)
                reviewer_error = "cannot read team roster for QA reviewers" if isinstance(members, Refusal) else ""
                names = (
                    []
                    if isinstance(members, Refusal)
                    else [value for member in members for value in (member.get("name"), member.get("alias")) if value]
                )
                stage = getattr(loaded.profile, "container_stage", "sprint")
                graph = build_graph(settings["root"], stage, rows)
                phase_data = phase._raw(beads_repo / ".atm-bd" / f"phase-{config.phase}.toml")
                plan = phase_data.get("plan")
                index, errors = (
                    read_index(beads_repo, plan, config.integration_branch)
                    if isinstance(plan, str) and plan
                    else ([], ["phase file needs a plan index path"])
                )
                checks = PlanChecks(
                    config.phase,
                    settings,
                    rows,
                    config.integration_branch or "",
                    names,
                    graph,
                    stage,
                    beads_repo,
                    plan or "",
                    index,
                    errors,
                    reviewer_error,
                )
                default = CoreProfile()
                issues = []
                checkers = default.plan_checks.copy()
                checkers.update(getattr(loaded.profile, "plan_checks", {}))
                for checker in checkers.values():
                    issues.extend(checker(checks))
                for warning in graph_warnings(config.phase, settings, rows, stage):
                    lines.append((_addressed(f"PLAN WARNING: {warning}", config, command), False))
                doctor = bd_doctor(
                    lambda args: run_command(
                        ["bd", *args],
                        cwd=beads_repo,
                        phase=config.phase,
                        error_id=ErrorId.PHASE_BEADS_INVALID,
                        timeout=START_STOP_COMMAND_TIMEOUT_SECONDS,
                    )
                )
                if isinstance(doctor, Refusal) or doctor.returncode:
                    lines.append((_addressed("PLAN WARNING: bd doctor could not complete", config, command), False))
                else:
                    try:
                        checks = json.loads(doctor.stdout).get("checks", [])
                        if any(isinstance(check, dict) and check.get("status") == "error" for check in checks):
                            lines.append(
                                (_addressed("PLAN WARNING: bd doctor reported errors", config, command), False)
                            )
                    except (TypeError, ValueError, AttributeError):
                        lines.append(
                            (_addressed("PLAN WARNING: bd doctor returned invalid JSON", config, command), False)
                        )
            except (TypeError, ValueError, RuntimeError) as error:
                raise CommandFailure(f"PHASE_BEADS_INVALID: plan verification failed: {error}") from error
            if issues:
                raise CommandFailure("PHASE_BEADS_INVALID: " + "; ".join(issues))
        try:
            findings = loaded.profile.validate(loaded.context)
        except CommandFailure:
            raise  # a profile's own typed refusal keeps its remedy
        except Exception as error:
            raise _refusal(ErrorId.PLUGIN_FINDINGS, Hook.START) from error
        if not isinstance(findings, list) or any(not isinstance(item, Finding) for item in findings):
            raise _refusal(ErrorId.PLUGIN_FINDINGS, Hook.START)
        remedy = Refusal(ErrorId.PLUGIN_FINDINGS).message(Hook.START).partition(": ")[2]
        for finding in findings:
            found = Refusal(ErrorId.PLUGIN_FINDINGS, finding=finding.id, blocking=str(finding.blocking).lower())
            lines.append((_addressed(f"{found.message()}. {remedy}", config, command), finding.blocking))
        if phase_lead_finding is not None:
            lines.append((_addressed(phase_lead_finding.message(Hook.START), config, command), False))
        for line, _ in lines:
            print(line, file=sys.stderr)
        if any(finding.blocking for finding in findings):
            raise _refusal(ErrorId.PLUGIN_FINDINGS, Hook.START)
    except CommandFailure as error:
        raise CommandFailure(_addressed(str(error), config, command)) from error


def verify(phase_name: str, *, cwd: Path | None = None, override: bool = False, argv: Sequence[str] = ()) -> None:
    _preflight(_load(phase_name, cwd, argv), override=override, command="verify")
    print(f"phase {phase_name}: valid")


def start(phase_name: str, *, cwd: Path | None = None, override: bool = False, argv: Sequence[str] = ()) -> None:
    config, beads_repo = _config(phase_name, cwd)
    caller = os.environ.get("ATM_IDENTITY", "")
    if caller not in (config.phase_lead, f"{config.phase_lead}@{config.team}"):
        message = Refusal(ErrorId.REQUEST_INVALID, field="caller").message(Hook.START)
        raise CommandFailure(f"{message} Run atm-bd start as {config.phase_lead}.")
    loaded = _load_profile(config, beads_repo, argv)
    _preflight(loaded, override=override, command="start")
    previous_installed_record = None
    try:
        commands = loaded.profile.start(loaded.context)
        previous_installed_record = _record_installed_python(beads_repo)
        _run(commands, loaded, Hook.START)
    except Exception as error:
        try:
            undo = [*atm.stop_commands(config.phase), *loaded.profile.stop(loaded.context)]
            rollback = atm.run_commands(undo, config.team, config.phase, beads_repo)
            if rollback is not None:
                raise CommandFailure(f"{error}\nRollback failed: {rollback.message(Hook.START)}") from error
        finally:
            if previous_installed_record is not None:
                record = beads_repo / ".atm-bd" / "installed.toml"
                record.write_bytes(previous_installed_record[0])
                interpreter_file = record.parent / "python"
                if previous_installed_record[1] is None:
                    interpreter_file.unlink(missing_ok=True)
                else:
                    interpreter_file.write_bytes(previous_installed_record[1])
        raise


def stop(phase_name: str, *, cwd: Path | None = None, argv: Sequence[str] = ()) -> None:
    beads_repo = (Path.cwd() if cwd is None else cwd).resolve()
    identity = phase.load_identity_for_stop(beads_repo, phase_name)
    if not isinstance(identity, tuple):
        raise CommandFailure(identity.message(Hook.STOP))
    phase_name, team = identity
    refusal = atm.disable_phase(team, phase_name, beads_repo)  # first, so a broken phase file or profile still stops
    if refusal is not None:
        raise CommandFailure(refusal.message(Hook.STOP))
    config = phase.load(beads_repo, phase_name, allow_missing_phase_lead=True)
    if isinstance(config, Refusal):
        print(config.message(Hook.START), file=sys.stderr)
        return
    loaded = _load_profile(config, beads_repo, argv)
    _run(loaded.profile.stop(loaded.context), loaded, Hook.STOP)


def console(phase_name: str, *, cwd: Path | None = None, argv: Sequence[str] = ()) -> int:
    loaded = _load(phase_name, cwd, argv)
    return int(loaded.profile.console(loaded.context))


def cron(phase_name: str, *, cwd: Path | None = None, argv: Sequence[str] = ()) -> None:
    """One headless tick: the core runs the atm commands the profile's cron method returns."""
    loaded = _load(phase_name, cwd, argv)
    _run(loaded.profile.cron(loaded.context), loaded, Hook.START)


INCOMPLETE = (
    "INCOMPLETE: beads may be missing from these queues and from cron until the errors in must_fix are fixed. "
    "Phase-lead: fix them now; this is your responsibility."
)


KINDS = ("hook", "cron")
NOT_RUNNING = "PHASE NOT RUNNING: phase {phase} has no active atm {missing}; run atm-bd start to run it."


def _idle_agents(loaded: _Loaded) -> list[str]:
    """Team members with no assigned or active atm task."""
    config, repo = loaded.config, loaded.context.beads_repo
    members = atm._members(config.team, config.phase, repo, None, None)
    if isinstance(members, Refusal):
        raise CommandFailure(members.message(Hook.START))
    busy = {task.assignee for task in collect_tasks(repo, [], config.team) if task.state != TaskState.COMPLETE}
    return [member["name"] for member in members if member.get("name") not in busy]


def queues(phase_name: str, *, cwd: Path | None = None, argv: Sequence[str] = ()) -> str:
    """The phase's status report: `must_fix` (the verify check's errors) first, then the queues and idle agents."""
    checked: list[tuple[str, bool]] = []  # the check prints these to stderr itself
    failures: list[str] = []
    missing: list[str] | None = None  # None: the registrations could not be read
    names = ("ready", "assigned", "in_flight", "blocked", "next_actions")
    report: dict[str, list | None] = {key: [] for key in names} | {"idle_agents": None}
    try:
        loaded = _load(phase_name, cwd, argv)
    except CommandFailure as error:
        failures.append(_addressed(str(error), None, "queues"))
    else:
        try:
            _preflight(loaded, override=False, command="queues", report=checked)
        except CommandFailure as error:
            failures.append(str(error))
        rows = [atm._rows(kind, loaded.config.phase, loaded.config.team, loaded.context.beads_repo) for kind in KINDS]
        if bad := next((row for row in rows if isinstance(row, Refusal)), None):
            failures.append(_addressed(bad.message(Hook.START), loaded.config, "queues"))
        else:  # the hook and cron registrations that atm-bd start makes and atm-bd stop ends
            live = {"active": True, "team": loaded.config.team, "phase": loaded.config.phase}
            missing = [k for k, r in zip(KINDS, rows) if not any(live.items() <= x.items() for x in r)]  # type: ignore[union-attr]
        value = loaded.profile.queues(loaded.context)
        report |= {name: getattr(value, name) for name in names}
        try:
            report["idle_agents"] = _idle_agents(loaded)
        except (CommandFailure, CronFailure) as error:
            failures.append(_addressed(str(error), loaded.config, "queues"))
    must_fix = [text for text, blocking in checked if blocking] + failures
    stopped = [NOT_RUNNING.format(phase=phase_name, missing=" and ".join(missing))] if missing else []
    for line in [*stopped, *failures, *([INCOMPLETE] if must_fix else [])]:
        print(line, file=sys.stderr)
    warnings = [text for text, blocking in checked if not blocking]
    running = None if missing is None else not missing
    status = INCOMPLETE if must_fix else "complete"
    return json.dumps({"must_fix": must_fix, "report": status, "running": running, "warnings": warnings, **report})


def install(name: str, repo: Path, argv: Sequence[str] = ()) -> None:
    try:
        profile = plugins.resolve(name)
    except plugins.ProfileUnavailable as error:
        raise CommandFailure(str(error)) from error
    record = repo / ".atm-bd" / "installed.toml"
    try:
        previous = record.read_bytes() if record.exists() else None
        document = tomllib.loads(previous.decode("utf-8")) if previous is not None else {}
        entry = document.get("atm-bd", {}).get("plugins", {}).get(name)
        old = entry.get("version") if entry is not None else None
        source = plugins.registry()[name] / "profile.toml"
        incoming = tomllib.loads(source.read_text(encoding="utf-8"))["version"]
        if not isinstance(incoming, str) or (old is not None and not isinstance(old, str)):
            raise ValueError("versions must be strings")
        new_version = Version(incoming)
        old_version = Version(old) if old is not None else None
        if old_version is not None and new_version.major < old_version.major:
            raise _refusal(
                ErrorId.PROFILE_DOWNGRADE,
                Hook.START,
                profile=name,
                old=old or "",
                incoming=incoming,
                major=str(old_version.major),
            )
    except (OSError, UnicodeError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise _refusal(
            ErrorId.PROFILE_VERSION_INVALID, Hook.START, profile=name, cause=str(error), record=str(record)
        ) from error
    ctx = context(name, repo, None, list(argv))
    try:
        bead_prefix = repo_config._prefix(repo)
        upgrade = getattr(profile, "upgrade", None)
        instructions = (
            upgrade(ctx, from_version=old, to_version=incoming)
            if old_version is not None and new_version.major > old_version.major and callable(upgrade)
            else profile.install(ctx)
        )
        plugins.install_shared_assets(repo, name)
        plugins.record_install(repo, name, incoming, bead_prefix=bead_prefix)
        _write_install_report(name, repo)
    except Exception:
        if previous is None:
            record.unlink(missing_ok=True)
        else:
            record.parent.mkdir(parents=True, exist_ok=True)
            record.write_bytes(previous)
        raise
    if entry is not None and old is None:
        print(f"Prior version of {name} was unknown; recorded {incoming} as the baseline.")
    if instructions:
        print("Agent instructions:\n" + "\n\n".join(cast(list[str], instructions)))


def _reports_version() -> str:
    from . import __version__

    if not __version__:
        raise CommandFailure("cannot write versioned reports: atm-bd version is unknown")
    return f"v{Version(__version__)}"


def _write_install_report(name: str, repo: Path) -> Path:
    record = tomllib.loads((repo / ".atm-bd" / "installed.toml").read_text(encoding="utf-8"))
    section = record["atm-bd"]
    plugin = section["plugins"][name]
    files = plugin.get("sha256", {})
    if not isinstance(files, dict):
        raise CommandFailure(f"installed file hashes missing for profile {name}")
    rows = "\n".join(
        f"<tr><td>{html.escape(path)}</td><td><code>{html.escape(str(digest))}</code></td></tr>"
        for path, digest in sorted(files.items())
    )
    title = f"atm-bd install report: {name}"
    report = (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        f'<meta name="report-status" content="pass"><title>{html.escape(title)}</title></head><body>'
        f"<h1>{html.escape(title)}</h1><p>atm-bd {html.escape(str(section['version']))}; "
        f"profile {html.escape(name)} {html.escape(str(plugin.get('version', 'unknown')))}.</p>"
        f"<table><thead><tr><th>Installed file</th><th>SHA-256</th></tr></thead><tbody>{rows}</tbody></table>"
        "</body></html>\n"
    )
    path = repo / "site" / "reports" / _reports_version() / name / "install.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(report, encoding="utf-8")
    return path


def profiles() -> list[str]:
    """One line per installed profile: its name and the version in its profile.toml."""
    lines = []
    for name, root in sorted(plugins.registry().items()):
        try:
            with (root / "profile.toml").open("rb") as source:
                version = tomllib.load(source).get("version", "unknown")
        except (OSError, ValueError) as error:
            version = f"unknown ({error})"
        lines.append(f"{name} {version}")
    return lines


def compile_profile(name: str, cwd: Path) -> int:
    """Run the alignment compiler on a profile: the cwd if its profile.toml names it, else the installed package."""
    here = cwd / "profile.toml"
    named = here.is_file() and tomllib.loads(here.read_text()).get("name") == name
    candidates = [cwd] if named else sorted((cwd / "plugins").glob("*/"))
    roots = {}
    for candidate in candidates:
        source = candidate / "profile.toml"
        if source.is_file() and (tomllib.loads(source.read_text()).get("name") == name or candidate.name == name):
            roots[name] = candidate
    installed = name not in roots
    root = plugins.registry().get(name) if installed else roots[name]
    if root is None or not root.is_dir():
        raise plugins.ProfileUnavailable(name, "profile source is not available in the repository or installed package")
    location = cwd if installed else root
    repo = next((p for p in (location, *location.parents) if (p / ".git").exists()), cwd)
    nested = root / "skills" / name
    if installed and nested.is_dir() and not (root / "formulas").is_dir():
        with tempfile.TemporaryDirectory(prefix="atm-bd-profile-") as scratch:
            staged = Path(scratch) / "source"
            shutil.copytree(nested, staged, ignore=shutil.ignore_patterns("tests", "diagrams", "__pycache__"))
            for item in ("profile.toml", "roles.toml"):
                if (root / item).is_file():
                    shutil.copy2(root / item, staged / item)
            if (root / "roles").is_dir():
                shutil.copytree(
                    root / "roles",
                    staged / "roles",
                    dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("tests", "diagrams", "__pycache__"),
                )
            scripts = staged / "scripts"
            if scripts.is_dir() and not (staged / "skills" / name / "scripts").exists():
                (staged / "skills" / name).mkdir(parents=True, exist_ok=True)
                (staged / "skills" / name / "scripts").symlink_to(scripts, target_is_directory=True)
            model = transaction_compiler.compile_transactions(staged, route_root=root.parent)
    else:
        model = transaction_compiler.compile_transactions(root, route_root=root.parent if installed else None)
    model["root"] = f"installed/{name}" if installed else root.resolve().relative_to(repo.resolve()).as_posix()
    from . import __version__

    model["version"] = __version__ or ""
    report_dir = repo / "site" / "reports" / _reports_version() / name
    report_dir.mkdir(parents=True, exist_ok=True)
    model_file = report_dir / "compiler.json"
    model_file.write_text(json.dumps(model, indent=2) + "\n", encoding="utf-8")
    if any(issue["status"] == "SC-COMPOSE MISSING" for issue in model["issues"]):
        for issue in model["issues"]:
            print(f"{issue['status']} {issue['where']} {issue['message']}", file=sys.stderr)
        return 1
    templates = Path(transaction_compiler.__file__).parent / "compiler_templates"
    pages = []
    for stage in (1, 2, 3):
        try:
            result = subprocess.run(
                [
                    "sc-compose",
                    "render",
                    "--root",
                    str(templates),
                    "--file",
                    f"stage{stage}.html.j2",
                    "--var-file",
                    str(model_file.resolve()),
                ],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                check=False,
            )
        except FileNotFoundError:
            print(
                f"SC-COMPOSE MISSING sc-compose was not found on PATH; install sc-compose 1.9.0, then rerun atm-bd compile {name}",
                file=sys.stderr,
            )
            return 1
        if result.returncode:
            raise CommandFailure(f"Cannot render compiler report: {result.stderr.strip()}")
        pages.append(result.stdout)
    report = report_dir / "compiler.html"
    between = lambda text, tag: text.split(f"<{tag}>", 1)[1].split(f"</{tag}>", 1)[0]
    head = between(pages[2], "head")  # stage 3 head: Graphviz script and styles
    legend = "".join(
        f'<span style="background:{c.split(",")[0]};border:1px solid {c.split(",")[1]};padding:2px 6px;margin-right:6px">{k}</span>'
        for k, c in transaction_compiler.COLORS.items()
    )
    bodies = "<hr/>".join(between(page, "body") for page in pages)
    page = f'<!DOCTYPE html><html lang="en"><head>{head}</head><body><p>{legend}</p>{bodies}</body></html>'
    report.write_text(re.sub(r"\.claude/(?:references|skills/[^/\s<\"&]+(?:/templates)?)/", "", page), encoding="utf-8")
    print(f"Compiler report: {report}")
    for issue in model["issues"]:
        print(f"{issue['status']} {issue['where']} {issue['message']}", file=sys.stderr)
    return int(bool(model["issues"]))


def _hook_input() -> dict:
    """The hook JSON object on stdin; empty when stdin is a terminal or holds no object."""
    try:
        data = {} if sys.stdin.isatty() else json.load(sys.stdin)
    except (ValueError, OSError):
        data = {}
    return data if isinstance(data, dict) else {}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="atm-bd")
    parser.add_argument("--version", action="version", version=f"atm-bd {plugins.__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("start", "verify", "stop", "console", "cron", "queues", "plan-export"):
        commands.add_parser(name).add_argument("--phase", required=True)
    for name in ("start", "verify"):
        commands.choices[name].add_argument("--override", action="store_true")
    commands.choices["queues"].description = (
        "Status report for the phase-lead, the user or an oversight agent, as one JSON object. `must_fix` comes "
        "first: each error of the `verify` check with its remedy; fix them now. `running` is false when the phase "
        "is not running. `warnings` holds non-blocking findings. Then the bd-ready beads not yet dispatched "
        "(`ready`), the other queues, and `idle_agents`: team members with no task assigned. Exits 0."
    )
    install_parser = commands.add_parser("install")
    install_parser.add_argument("plugin")
    install_parser.add_argument("--repo", type=Path, default=Path.cwd())
    commands.add_parser("profiles")
    commands.add_parser("compile").add_argument("plugin")
    instructions_parser = commands.add_parser("instructions")
    instructions_parser.add_argument("--identity")
    session_parser = commands.add_parser("session-start")
    for harness_parser in (instructions_parser, session_parser):
        harness_parser.add_argument("--harness", choices=("claude", "codex", "cursor"), required=True)
    lint_parser = commands.add_parser(
        "lint", description="Check installed profile files against .atm-bd/installed.toml."
    )
    lint_parser.add_argument("--profile")
    lint_parser.add_argument("--repo", type=Path, default=Path.cwd())
    hooks_parser = commands.add_parser("install-hooks")
    hooks_parser.add_argument("--dry-run", action="store_true")
    args, rest = parser.parse_known_args(argv)  # words the core does not parse go to the profile as ctx.argv
    if rest and args.command not in ("start", "verify", "stop", "console", "cron", "queues", "install"):
        parser.error(f"unrecognized arguments: {' '.join(rest)}")
    try:
        if args.command == "start":
            start(args.phase, override=args.override, argv=rest)
        elif args.command == "verify":
            verify(args.phase, override=args.override, argv=rest)
        elif args.command == "plan-export":
            plan_export(args.phase)
        elif args.command == "stop":
            stop(args.phase, argv=rest)
        elif args.command == "console":
            return console(args.phase, argv=rest)
        elif args.command == "cron":
            cron(args.phase, argv=rest)
        elif args.command == "queues":
            print(queues(args.phase, argv=rest))
        elif args.command == "compile":
            return compile_profile(args.plugin, Path.cwd())
        elif args.command == "lint":
            from .lint import lint

            findings = lint(args.repo, args.profile)
            print("\n".join(findings)) if findings else None
            return int(bool(findings))
        elif args.command == "profiles":
            print("\n".join(profiles()))
        elif args.command == "install-hooks":
            from .session_start.install import install as install_hooks

            install_hooks(Path.home(), dry_run=args.dry_run)
        elif args.command == "session-start":
            from .session_start.runner import run

            print(json.dumps(run(args.harness, _hook_input())))
        elif args.command == "instructions":
            session = _hook_input().get("session_id")
            session = session if isinstance(session, str) and session else "unavailable"
            for line in instructions.resolve(Path.cwd(), args.harness, args.identity, session):
                print(line)
        else:
            install(args.plugin, args.repo, rest)  # never the global session hooks: atm-bd install-hooks does that
    except Exception as error:  # noqa: BLE001 - CLI failures are standard text errors with nonzero status.
        print(str(error), file=sys.stderr)
        return 1
    return 0
