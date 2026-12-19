"""The atm-bd command line: each phase command loads the phase's profile and calls its method."""
# REQ-ABD-0036: a profile is one class with eight methods, and the core dispatches each command to one of them

from __future__ import annotations

import argparse
import html
import json
import os
import re
import subprocess
import sys
import tomllib
from collections.abc import Sequence
from pathlib import Path
from typing import cast

from atm_bd_types import ErrorId, Finding, Hook, PhaseConfig, PhaseContext, Refusal, TaskState
from packaging.version import Version

from . import (
    START_STOP_COMMAND_TIMEOUT_SECONDS,
    atm,
    instructions,
    phase,
    plugins,
    repo_config,
    transaction_compiler,
    venvs,
)
from .bd import Bd, BdError
from .cron_collect import assign_actions, collect_tasks
from .cron_errors import CommandFailure, CronFailure
from .models.beads import Bead, validate_phase
from .models.route_contract import load_model, profile_modules
from .plan_graph import build_graph, export_graph
from .profile import CoreProfile, _load_profile, _Loaded, context


def _refusal(id: ErrorId, hook: Hook, **context: str) -> CommandFailure:
    return CommandFailure(Refusal(id, **context).message(hook))


def plan_export(phase_name: str, *, cwd: Path | None = None) -> None:
    """Export the console index and DAG from a single live bead snapshot."""
    config, repo = _config(phase_name, cwd)
    profile = _load_profile(config, repo).profile
    raw = phase._raw(repo / ".atm-bd" / f"phase-{phase_name}.toml")
    if isinstance(raw, Refusal):
        raise CommandFailure(raw.message(Hook.START))
    settings = dict(raw.get("plugin") or {})
    root = settings["root"] = raw.get("root")
    plan = raw.get("plan")
    if not isinstance(root, str) or not root or not isinstance(plan, str):
        raise CommandFailure("PHASE_CONFIG_INVALID: phase file needs root and plan")
    try:
        beads = Bd(repo, timeout=START_STOP_COMMAND_TIMEOUT_SECONDS).plan_beads(phase_name, root=root)
        graph = build_graph(root, getattr(profile, "container_stage", "sprint"), beads)
        index, dag = export_graph(repo, phase_name, plan, graph)
        bead_export = index.with_name(f"phase-{phase_name}.beads.jsonl")
        bead_export.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in beads), encoding="utf-8")
    except (OSError, TypeError, ValueError) as error:
        raise CommandFailure(f"PHASE_BEADS_INVALID: cannot export plan: {error}") from error
    print(f"Wrote {index}, {dag} and {bead_export}")


# ADR-ABD-0001: atm-bd uses its primary checkout (an explicit path is used as given)
def _repo(cwd: Path | None) -> Path:
    return cwd.resolve() if cwd else venvs.repo_root(Path.cwd())


def _config(phase_name: str, cwd: Path | None) -> tuple[PhaseConfig, Path]:
    beads_repo = _repo(cwd)
    config = phase.load(beads_repo, phase_name)
    if isinstance(config, Refusal):
        raw = phase._raw(beads_repo / ".atm-bd" / f"phase-{phase_name}.toml")
        plugin = raw.get("plugin") if isinstance(raw, dict) else None
        if isinstance(raw, dict) and raw and (not isinstance(plugin, dict) or not plugin.get("profile")):
            raise CommandFailure(
                f"{config.message(Hook.START)} Set [plugin].profile to an installed profile: {', '.join(sorted(plugins.specs())) or 'none'}."
            )
        raise CommandFailure(config.message(Hook.START))
    return config, beads_repo


def _load(phase_name: str, cwd: Path | None, argv: Sequence[str] = ()) -> _Loaded:
    return _load_profile(*_config(phase_name, cwd), argv)


def _phase_root(repo: Path, name: str) -> tuple[str | None, dict]:
    raw = phase._raw(repo / ".atm-bd" / f"phase-{name}.toml")
    if isinstance(raw, Refusal):
        raise CommandFailure(raw.message(Hook.START))
    root = raw.get("root")
    return (root if isinstance(root, str) else None), raw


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
        selected = venvs.skill_version(beads_repo, config.plugin.profile) if command == "start" else None
        if selected is not None:
            available = venvs.distribution(config.plugin.profile)
            floor = venvs.floor_warning(beads_repo, config.plugin.profile, available)
            if floor:
                print(floor, file=sys.stderr)
            if Version(selected) < Version(available.version):
                warning = f"PROFILE_VERSION_OLDER: {config.plugin.profile} {selected} is older than {available.version}"
                if not override:
                    raise CommandFailure(f"{warning}; use --override to continue")
                print(warning, file=sys.stderr)
        phase_lead_finding = atm.validate_phase_lead(config, beads_repo)
        if phase_lead_finding is not None and phase_lead_finding.id != ErrorId.PHASE_LEAD_NOT_ON_TEAM:
            raise CommandFailure(phase_lead_finding.message(Hook.START))
        try:
            findings = loaded.profile.validate(loaded.context)
        except CommandFailure:
            raise  # a profile's own typed refusal keeps its remedy
        except Exception as error:
            raise _refusal(ErrorId.PLUGIN_FINDINGS, Hook.START) from error
        transaction_compiler.verify_hook_contract(config, beads_repo)
        if not isinstance(findings, list) or any(not isinstance(item, Finding) for item in findings):
            raise _refusal(ErrorId.PLUGIN_FINDINGS, Hook.START)
        remedy = Refusal(ErrorId.PLUGIN_FINDINGS).message(Hook.START).partition(": ")[2]
        for finding in findings:
            if finding.id.startswith("PLAN WARNING:") and not finding.blocking:
                lines.append((_addressed(finding.id, config, command), False))
                continue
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


def verify(
    phase_name: str,
    *,
    cwd: Path | None = None,
    override: bool = False,
    argv: Sequence[str] = (),
    plan: Path | None = None,
) -> None:
    repo = _repo(cwd)
    loaded = _load(phase_name, repo, argv)
    root, raw = _phase_root(repo, phase_name)
    if plan is None:
        if root:
            beads = Bd(repo, timeout=START_STOP_COMMAND_TIMEOUT_SECONDS).phase(phase_name, include_closed=True)
            _validate_bead_models(
                beads,
                root=root,
                profile=(raw.get("plugin") or {}).get("profile", ""),
                match=raw.get("match"),
                phase=phase_name,
            )
        _preflight(loaded, override=override, command="verify")
    else:
        config_path = repo / ".atm-bd" / f"phase-{phase_name}.toml"
        configured = raw.get("plan")
        source = (repo / plan).resolve()
        if isinstance(configured, str) and configured:
            index = (repo / configured).resolve()
            if source not in (index, index.with_suffix(".beads.jsonl")):
                raise CommandFailure(
                    f"PLAN_INPUT_INVALID: {plan} does not match {config_path}; use {index} or its .beads.jsonl export"
                )
            if source == index:
                source = index.with_suffix(".beads.jsonl")
        try:
            beads = [json.loads(line) for line in source.read_text(encoding="utf-8").splitlines() if line.strip()]
        except (OSError, ValueError, TypeError) as error:
            raise CommandFailure(
                f"PLAN_INPUT_INVALID: {config_path} or {source}: {error}; pour the phase and run atm-bd plan-export --phase {phase_name}"
            ) from error
        if root is not None:
            _validate_bead_models(
                beads,
                root=root,
                profile=(raw.get("plugin") or {}).get("profile", ""),
                match=raw.get("match"),
                phase=phase_name,
            )
        validate = getattr(loaded.profile, "validate_plan", None)
        if not callable(validate):
            raise CommandFailure("PLAN_VALIDATION_UNAVAILABLE: profile has no static plan checks")
        findings = cast(list[Finding], validate(loaded.context, beads))
        print(
            "Plan mode checks: model, branch, stack, index and profile attachment; live roster, version and bd skipped."
        )
        if findings:
            raise CommandFailure("\n".join(finding.id for finding in findings))
    print(f"phase {phase_name}: valid")


def _validate_bead_models(
    beads: list[dict], *, root: str, profile: str = "", match: list[str] | None = None, phase: str = ""
) -> list[str]:
    if next((b for b in beads if isinstance(b, dict) and b.get("id") == root), {}).get("status") == "closed":
        return []
    try:
        models = {}
        root_path = plugins.profile_root(profile)
        if root_path:
            manifest = tomllib.loads((root_path / "profile.toml").read_text())
            skill = root_path / "scripts"
            if not skill.is_dir():
                skill = root_path / "skills" / profile / "scripts"
            declarations = manifest.get("bead_models", {})
            with profile_modules(skill, declarations.values()):
                models = {stage: load_model(spec, Bead) for stage, spec in declarations.items()}
        issues = validate_phase(beads, root=root, models=models, match=match, phase=phase)
    except (AttributeError, ImportError, KeyError, OSError, TypeError, ValueError) as error:
        raise CommandFailure(f"PHASE_BEADS_INVALID: {error}") from error
    if issues:
        raise CommandFailure(f"PHASE_BEADS_INVALID: {'; '.join(issues)}")
    return []


def start(phase_name: str, *, cwd: Path | None = None, override: bool = False, argv: Sequence[str] = ()) -> None:
    config, beads_repo = _config(phase_name, cwd)
    caller = os.environ.get("ATM_IDENTITY", "")
    if caller not in (config.phase_lead, f"{config.phase_lead}@{config.team}"):
        message = Refusal(ErrorId.REQUEST_INVALID, field="caller").message(Hook.START)
        raise CommandFailure(f"{message} Run atm-bd start as {config.phase_lead}.")
    loaded = _load_profile(config, beads_repo, argv)
    _preflight(loaded, override=override, command="start")
    try:
        commands = loaded.profile.start(loaded.context)
        _run(commands, loaded, Hook.START)
    except Exception as error:
        undo = [*atm.stop_commands(config.phase), *loaded.profile.stop(loaded.context)]
        rollback = atm.run_commands(undo, config.team, config.phase, beads_repo)
        if rollback is not None:
            raise CommandFailure(f"{error}\nRollback failed: {rollback.message(Hook.START)}") from error
        raise


def stop(phase_name: str, *, cwd: Path | None = None, argv: Sequence[str] = ()) -> None:
    beads_repo = _repo(cwd)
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


def cancel(phase_name: str, reason: str, *, cwd: Path | None = None, runner=None) -> None:
    config, repo = _config(phase_name, cwd)
    if runner is not None and not hasattr(config, "plugin"):
        return CoreProfile().cancel(PhaseContext("", config, {}, "", "", repo, repo, []), reason, runner=runner)
    loaded = _load_profile(config, repo)
    cancel_hook = getattr(loaded.profile, "cancel", None) or CoreProfile().cancel
    if runner is not None and getattr(cancel_hook, "__func__", None) is CoreProfile.cancel:
        return CoreProfile.cancel(cast(CoreProfile, cancel_hook.__self__), loaded.context, reason, runner=runner)
    cancel_hook(loaded.context, reason)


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


def _dispatch_warnings(loaded: _Loaded) -> list[str]:
    config, ctx = loaded.config, loaded.context
    profile = config.plugin.profile
    template_root = plugins.profile_root(profile)
    if template_root is None:
        raise CommandFailure(f"PROFILE_UNAVAILABLE: install profile {profile}, then retry")
    ready = Bd(ctx.beads_repo).ready(config.phase)
    _, skips = assign_actions(
        {"team": config.team, "caller": {"identity": ctx.identity}},
        ready,
        template_root,
        f"{profile}.cron",
        extra_values=lambda _bead: {"templates": f".atm-bd/{profile}/templates", "primary": str(ctx.beads_repo)},
    )
    return [skip["body"] for skip in skips]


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
    dispatch_warnings: list[str] = []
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
            dispatch_warnings = _dispatch_warnings(loaded)
        except (CommandFailure, CronFailure, BdError) as error:
            failures.append(_addressed(str(error), loaded.config, "queues"))
        try:
            report["idle_agents"] = _idle_agents(loaded)
        except (CommandFailure, CronFailure) as error:
            failures.append(_addressed(str(error), loaded.config, "queues"))
    must_fix = [text for text, blocking in checked if blocking] + failures
    stopped = [NOT_RUNNING.format(phase=phase_name, missing=" and ".join(missing))] if missing else []
    for line in [*stopped, *failures, *([INCOMPLETE] if must_fix else [])]:
        print(line, file=sys.stderr)
    warnings = [text for text, blocking in checked if not blocking] + dispatch_warnings
    running = None if missing is None else not missing
    status = INCOMPLETE if must_fix else "complete"
    return json.dumps({"must_fix": must_fix, "report": status, "running": running, "warnings": warnings, **report})


def install(name: str, repo: Path, argv: Sequence[str] = (), *, pyproject: Path | None = None) -> None:
    try:
        profile = plugins.resolve(name, repo)
    except plugins.ProfileUnavailable as error:
        raise CommandFailure(str(error)) from error
    record = repo / ".atm-bd" / "installed.toml"
    try:
        previous = record.read_bytes() if record.exists() else None
        document = tomllib.loads(previous.decode("utf-8")) if previous is not None else {}
        entry = document.get("atm-bd", {}).get("plugins", {}).get(name)
        old = venvs.skill_version(repo, name, allow_unversioned=True)
        source = plugins.registry()[name] / "profile.toml"
        incoming = tomllib.loads(source.read_text(encoding="utf-8"))["version"]
        if not isinstance(incoming, str) or (old is not None and not isinstance(old, str)):
            raise ValueError("versions must be strings")
        new_version = Version(incoming)
        old_version = Version(old) if old is not None else None
        if old_version is not None and new_version < old_version:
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
        _write_install_report(name, repo, pyproject) if pyproject else _write_install_report(name, repo)
        (repo / ".atm-bd/python").unlink(missing_ok=True)
    except Exception:
        plugins.restore(record, previous)
        raise
    while True:
        manifests = tomllib.loads(record.read_text(encoding="utf-8"))["atm-bd"].get("plugins", {})
        current = manifests.get(name, {})
        bases = plugins._installed_bases(name, current)
        peer = next(
            (
                p
                for p, e in manifests.items()
                if p != name
                and isinstance(e, dict)
                and any(
                    base in plugins._installed_bases(p, e)
                    and {k: v for k, v in current.get("sha256", {}).items() if k.startswith(f".atm-bd/{base}/")}
                    != {k: v for k, v in e.get("sha256", {}).items() if k.startswith(f".atm-bd/{base}/")}
                    for base in bases
                )
            ),
            None,
        )
        if peer is None:
            break
        try:
            install(peer, repo, pyproject=pyproject)
        except Exception as error:
            raise CommandFailure(
                f"Shared-base upgrade failed for {peer}: {error}; run atm-bd install {peer} to finish the shared-base upgrade"
            ) from error
    if old_version is not None and (selected := plugins.implementation(name, repo)):
        print(f"Profile {name} implementation override: {selected}")
    if entry is not None and old is None:
        print(f"Prior version of {name} was unknown; recorded {incoming} as the baseline.")
    if instructions:
        print("Agent instructions:\n" + "\n\n".join(cast(list[str], instructions)))


def _reports_version(repo: Path, pyproject: Path | None = None) -> str:
    path = repo / (pyproject or Path("pyproject.toml"))
    from . import __version__

    if pyproject is None and not path.is_file() and __version__:  # consumer repo: no pyproject
        return f"v{Version(__version__)}"
    try:
        return f"v{Version(tomllib.loads(path.read_text(encoding='utf-8'))['project']['version'])}"
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise CommandFailure(f"REPORT_VERSION_INVALID: {path}: {error}; supply --pyproject <path>") from error


def _write_install_report(name: str, repo: Path, pyproject: Path | None = None) -> Path:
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
    path = repo / "site" / "reports" / _reports_version(repo, pyproject) / name / "install.html"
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


def _runtime_route_root(name: str, repo: Path) -> Path:
    version = venvs.skill_version(repo, name)
    dist = venvs.distribution(name)
    if version is None:
        raise CommandFailure(f"PROFILE_ENVIRONMENT_INVALID: run `atm-bd install {name}`")
    environment = venvs.environment(dist.metadata["Name"], version)
    entry = next((item for item in dist.entry_points if item.group == "atm_bd.plugins" and item.name == name), None)
    if entry is None:
        raise CommandFailure(f"PROFILE_ENVIRONMENT_INVALID: run `atm-bd install {name}`")
    module = entry.value.partition(":")[0].split(".")[0]
    site = next((environment / "lib").glob("python*/site-packages"))
    root = site / module / "assets" / "skills" / name / "scripts"
    if not venvs._matches(environment / "bin/python", dist.metadata["Name"], version) or not root.is_dir():
        raise CommandFailure(f"PROFILE_ENVIRONMENT_INVALID: run `atm-bd install {name} {version}`")
    return root


def compile_profile(name: str, cwd: Path, *, pyproject: Path | None = None) -> int:
    """Compile only the selected profile's recorded files installed in this repository."""
    from . import lint

    installed = lint._installed_files(cwd, name, include_shared=False)
    reference_files = lint._installed_files(cwd, name)
    all_installed = lint._installed_files(cwd)
    if not installed:
        raise plugins.ProfileUnavailable(name, "profile is not installed in this repository")
    route_root = _runtime_route_root(name, cwd)
    assets = route_root.parents[2]
    profile_path = assets / "profile.toml"
    if not profile_path.is_file() or not (assets / "roles.toml").is_file():
        missing = "profile.toml" if not profile_path.is_file() else "roles.toml"
        raise plugins.ProfileUnavailable(name, f"{missing} is missing from the selected profile environment")
    sources = {"profile.toml": profile_path, "roles.toml": assets / "roles.toml"}
    for relative in sorted(installed):
        path = Path(relative)
        parts = path.parts
        if parts[0] == ".atm-bd" and len(parts) > 2:
            logical = Path(*parts[2:])
        elif parts[:3] == (".claude", "skills", name) and len(parts) > 3:
            logical = Path(*parts[3:])
        else:
            continue
        if logical.parts[0] == "scripts":
            logical = Path("skills", name, *logical.parts)
        if logical.parts[0] in {"formulas", "templates", "roles", "references", "scripts", "skills"}:
            sources[logical.as_posix()] = cwd / relative
    model = transaction_compiler.compile_transactions(cwd, sources=sources)
    profile = plugins.resolve(name, cwd)
    graphs, hook_issues = transaction_compiler.hook_stage(profile, route_root.parent)
    model["link"]["hook_graphs"] = graphs
    model["issues"].extend(hook_issues)
    if not graphs and not hook_issues:
        print("hooks: no specs")
    references = {rel: writers[0][:2] for rel, writers in reference_files.items()}
    names = {owner for writers in all_installed.values() for _, owner, _ in writers} - {"atm-bd"}
    known_paths = {relative for relative, writers in all_installed.items() if writers[0][0].is_file()}
    refs, _ = lint._references(cwd, references, names, known_paths)
    model["issues"].extend(
        {"status": "MISSING REFERENCE", "where": finding.split(": ", 1)[0], "message": finding.split(": ", 1)[1]}
        for finding in refs
    )
    model["root"] = f"installed/{name}"
    from . import __version__

    model["version"] = __version__ or ""
    report_dir = cwd / "site" / "reports" / _reports_version(cwd, pyproject) / name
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
    verify_path = commands.choices["verify"].add_mutually_exclusive_group()
    verify_path.add_argument("--plan", type=lambda value: Path(value).resolve())
    verify_path.add_argument("--repo", type=Path)
    commands.choices["queues"].description = (
        "Status report for the phase-lead, the user or an oversight agent, as one JSON object. `must_fix` comes "
        "first: each error of the `verify` check with its remedy; fix them now. `running` is false when the phase "
        "is not running. `warnings` holds non-blocking findings. Then the bd-ready beads not yet dispatched "
        "(`ready`), the other queues, and `idle_agents`: team members with no task assigned. Exits 0."
    )
    cancel_parser = commands.add_parser("cancel")
    cancel_parser.add_argument("--phase", required=True)
    cancel_parser.add_argument("--reason", required=True)
    install_parser = commands.add_parser("install")
    install_parser.add_argument("plugin")
    install_parser.add_argument("profile_version", nargs="?")
    install_parser.add_argument("--repo", type=Path, default=Path.cwd())
    install_parser.add_argument("--pyproject", type=Path)
    install_parser.add_argument("--wheel", type=Path)
    commands.add_parser("profiles")
    compile_parser = commands.add_parser("compile")
    compile_parser.add_argument("plugin")
    compile_parser.add_argument("--pyproject", type=Path)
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
        if args.command == "verify" and args.plan:  # the plan's own worktree
            args.repo = venvs.repo_root(args.plan.parent, primary=False)
        if hasattr(args, "phase"):
            config, repo = _config(args.phase, getattr(args, "repo", None))
            if config.plugin.profile not in plugins.registry():
                try:  # ADR-ABD-0010: re-executes under the profile's Python
                    python = Path(venvs.selected(repo, config.plugin.profile))
                except (OSError, ValueError) as error:
                    raise CommandFailure(str(error)) from error
                if Path(sys.prefix).resolve() != python.parent.parent.resolve():
                    return subprocess.run(
                        [str(python), "-Im", "atm_bd", *(argv if argv is not None else sys.argv[1:])], check=False
                    ).returncode
        if args.command == "start":
            start(args.phase, override=args.override, argv=rest)
        elif args.command == "verify":
            verify(args.phase, cwd=args.repo, override=args.override, argv=rest, plan=args.plan)
        elif args.command == "plan-export":
            plan_export(args.phase)
        elif args.command == "stop":
            stop(args.phase, argv=rest)
        elif args.command == "cancel":
            cancel(args.phase, args.reason)
        elif args.command == "console":
            return console(args.phase, argv=rest)
        elif args.command == "cron":
            cron(args.phase, argv=rest)
        elif args.command == "queues":
            print(queues(args.phase, argv=rest))
        elif args.command == "compile":
            return compile_profile(args.plugin, _repo(None), pyproject=args.pyproject)
        elif args.command == "lint":
            from .lint import lint

            findings = lint(args.repo, args.profile, report_count=True)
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
            for line in instructions.resolve(_repo(None), args.harness, args.identity, session):
                print(line)
        else:
            dist = venvs.distribution(args.plugin)
            selected = str(Version(args.profile_version or dist.version))
            previous = venvs.skill_version(args.repo, args.plugin, allow_unversioned=True)
            if previous is not None and Version(selected) < Version(previous):
                raise CommandFailure(
                    f"PROFILE_DOWNGRADE: {args.plugin} {previous} -> {selected}; select {previous} or newer"
                )
            python = venvs.ensure(
                dist,
                selected,
                wheel=args.wheel and args.wheel.resolve(),
                pyproject=args.pyproject and (args.repo / args.pyproject).resolve(),
            )
            if Path(sys.prefix).resolve() != python.parent.parent.resolve():
                command = [str(python), "-Im", "atm_bd", "install", args.plugin, selected, "--repo", str(args.repo)]
                if args.pyproject:
                    command += ["--pyproject", str(args.pyproject)]
                if args.wheel:
                    command += ["--wheel", str(args.wheel.resolve())]
                return subprocess.run([*command, *rest], check=False).returncode
            install(args.plugin, args.repo, rest, pyproject=args.pyproject)  # never the global session hooks
    except Exception as error:  # noqa: BLE001 - CLI failures are standard text errors with nonzero status.
        print(str(error), file=sys.stderr)
        return 1
    return 0
