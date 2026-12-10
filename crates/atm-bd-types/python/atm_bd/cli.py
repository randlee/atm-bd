"""The atm-bd command line: each phase command loads the phase's profile and calls its method."""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import tomllib
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from atm_bd_types import ErrorId, Finding, Hook, PhaseConfig, Refusal, TaskState
from packaging.version import InvalidVersion, Version

from . import START_STOP_COMMAND_TIMEOUT_SECONDS, atm, instructions, phase, plugins
from .command import run as run_command
from .cron_collect import collect_tasks
from .cron_errors import CronFailure
from .profile import PhaseContext, PhaseProfile, context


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
        beads_refusal = _validate_beads(beads_repo, config.phase)
        if beads_refusal is not None:
            raise CommandFailure(beads_refusal.message(Hook.START))
        try:
            findings = loaded.profile.validate(loaded.context)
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
    profile.install(context(name, repo, None, list(argv)))
    plugins.record_install(repo)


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
    if name not in roots:
        raise plugins.ProfileUnavailable(name, "profile source not found in cwd or cwd/plugins")
    env = {**os.environ, "PY": sys.executable, "PYTEST": f"{sys.executable} -m pytest", "PROFILE": name}
    chain = Path(__file__).with_name("compile") / "chain.sh"
    cmd = ["sh", str(chain), str(roots[name])]
    result = subprocess.run(cmd, stdin=subprocess.DEVNULL, check=False, env=env, capture_output=True, text=True)
    result.returncode = result.returncode or int(any(line.startswith("FAIL") for line in result.stdout.splitlines()))
    print(result.stdout, end="")
    print(result.stderr, end="", file=sys.stderr)
    root = roots[name]
    manifest = root / ("assets/roles.toml" if (root / "assets/roles.toml").is_file() else "roles.toml")
    roles = {"lead", "phase-lead", "dev", "qa", "architect", "sanity", "publisher"}
    if manifest.is_file():
        roles.update(tomllib.loads(manifest.read_text()).get("roles", {}))
    roles = sorted(role for role in roles if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", role))
    rows = []
    with tempfile.TemporaryDirectory(prefix="atm-bd-compile-") as scratch:
        fake = Path(scratch) / "atm"
        fake.write_text(
            '#!/bin/sh\nprintf \'%s\\n\' "{\\"members\\":[{\\"name\\":\\"sample\\",\\"agent_type\\":\\"$COMPILER_ROLE\\"}]}"\n'
        )
        fake.chmod(0o700)
        for role in roles:
            role_env = {
                **env,
                "ATM_TEAM": "compiler",
                "ATM_IDENTITY": "sample",
                "COMPILER_ROLE": role,
                "PATH": scratch + os.pathsep + env.get("PATH", ""),
            }
            output = subprocess.run(
                [sys.executable, "-m", "atm_bd", "instructions", "--harness", "claude", "--identity", "sample"],
                cwd=scratch,
                stdin=subprocess.DEVNULL,
                env=role_env,
                check=False,
                capture_output=True,
                text=True,
            )
            missing = output.returncode != 0 or not output.stdout.strip()
            rows.append((missing, role, output))
    escape = html.escape
    startup = "".join(
        f'<tr class="{"missing" if missing else "ok"}"><td>{"MISSING" if missing else "ok"}</td>'
        f"<td>{escape(role)}</td><td>claude</td><td><pre>{escape(output.stdout)}</pre></td>"
        f"<td><pre>{escape(output.stderr)}</pre></td><td>{output.returncode}</td></tr>"
        for missing, role, output in sorted(rows, key=lambda row: not row[0])
    )

    def table_rows(kind: str) -> str:
        entries = []
        for line in result.stdout.splitlines():
            if line.startswith(kind + "\t"):
                try:
                    entries.append(json.loads(line.split("\t", 1)[1]))
                except json.JSONDecodeError:
                    continue
        return "".join("<tr>" + "".join(f"<td>{escape(str(value))}</td>" for value in row) + "</tr>" for row in entries)

    edges = "".join(
        f"<tr><td>{escape(line.split(' ', 1)[0])}</td><td>{escape(line)}</td></tr>"
        for line in result.stdout.splitlines()
        if line.startswith(("ok edge ", "FAIL edge ", "FAIL diagram "))
    )
    failures = "".join(f"<li>{escape(line)}</li>" for line in result.stdout.splitlines() if line.startswith("FAIL "))
    report_dir = cwd / "site" / "reports" / "compiler" / name
    report_dir.mkdir(parents=True, exist_ok=True)
    profile_file = root / ("assets/profile.toml" if (root / "assets/profile.toml").is_file() else "profile.toml")
    version = str(tomllib.loads(profile_file.read_text()).get("version", ""))
    if not version and name in plugins.registry():
        installed = plugins.registry()[name] / "profile.toml"
        if installed.is_file():
            version = str(tomllib.loads(installed.read_text()).get("version", ""))
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError(f"{profile_file} must declare a major.minor.patch version")
    report = report_dir / f"compiler-report-{version.replace('.', '-')}.html"
    install_dir = cwd / "site" / "reports" / "install" / name
    install = next(iter(sorted(install_dir.glob("*.html"))), None) if install_dir.is_dir() else None
    link = (
        f'<p><a href="{escape(os.path.relpath(install, report_dir), quote=True)}">Install report</a></p>'
        if install
        else ""
    )
    report.write_text(
        f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>{escape(name)} compiler report</title>
<style>body{{font-family:sans-serif}}table{{border-collapse:collapse}}td,th{{border:1px solid #999;padding:.4em}}.missing{{color:#b00020;font-weight:bold}}pre{{white-space:pre-wrap}}</style>
<h1>{escape(name)} compiler report</h1><p>Chain exit: {result.returncode}</p>{link}
<h2>Startup instructions</h2><table><tr><th>Status</th><th>Role</th><th>Harness</th><th>Output</th><th>Error</th><th>Exit</th></tr>{startup}</table>
<h2>Workflow paths</h2><table><tr><th>Status</th><th>Entry</th><th>Formula / step [stage]</th><th>Task template</th><th>Assign hook</th><th>Task / bead</th><th>Close template</th><th>Close hook result</th><th>ATM actions</th></tr>{table_rows("WORKFLOW")}{table_rows("CRON")}</table>
<h2>Diagram-edge tests</h2><table><tr><th>Status</th><th>Edge</th></tr>{edges}</table><h2>Failures</h2><ul>{failures}</ul></html>""",
        encoding="utf-8",
    )
    report.with_name("compiler-report.html").write_bytes(report.read_bytes())
    print(f"Compiler report: {report}")
    return result.returncode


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
    for name in ("start", "verify", "stop", "console", "cron", "queues"):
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
