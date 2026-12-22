"""The core default of every PhaseProfile method: a profile subclasses CoreProfile and overrides what differs."""

from __future__ import annotations

import argparse
import hashlib
import os
import tomllib
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from atm_bd_types import AtmCommand, Finding, Hook, PhaseConfig, PhaseContext, PhaseProfile, Refusal

from . import START_STOP_COMMAND_TIMEOUT_SECONDS, atm, phase, plan_graph, plugins
from .bd import Bd, BdError
from .cron_errors import CommandFailure
from .plan import plan_checks
from .plan.plan_checks import check_branch, check_index, check_model, check_reviewers, check_stack

TASK_HOOKS = ("task.close", "task.assign", "task.start")
PLAN_CHECKS = {
    "model": lambda checks: check_model(checks) + check_index(checks, 1),
    "index-missing": lambda checks: check_index(checks, 2),
    "index-extra": lambda checks: check_index(checks, 3),
    "branch": check_branch,
    "index-dependencies": lambda checks: check_index(checks, 5),
    "stack": check_stack,
    "reviewers": check_reviewers,
}


@dataclass(frozen=True)
class _Loaded:
    config: PhaseConfig
    profile: PhaseProfile
    context: PhaseContext


def _load_profile(config: PhaseConfig, beads_repo: Path, argv: Sequence[str] = ()) -> _Loaded:
    """The profile the phase file names, and the context its methods get."""
    name = config.plugin.profile
    try:
        profile = plugins.resolve(name, beads_repo)
    except plugins.ProfileUnavailable as error:
        raise CommandFailure(str(error)) from error
    return _Loaded(config, profile, context(name, beads_repo, config, list(argv)))


def context(
    name: str, repo: Path, config: PhaseConfig | None = None, argv: list[str] | None = None, identity: str | None = None
) -> PhaseContext:
    """The context the core hands a profile method; `config` is absent only for install."""
    return PhaseContext(
        profile=name,
        config=config,
        plugin=config.plugin.settings if config else {},
        team=config.team if config else "",
        identity=identity or os.environ.get("ATM_IDENTITY", ""),
        beads_repo=repo,
        main_repo=phase.main_repo(config, repo) if config else repo,
        argv=list(argv or ()),
    )


def profile_manifest(root: Path, name: str) -> dict:
    path = root / "skills" / name / "profile.toml"
    return tomllib.loads((path if path.is_file() else root / "profile.toml").read_text())


def route_table(root: Path, name: str) -> list[dict]:
    return profile_manifest(root, name).get("routes", [])


def _config(ctx: PhaseContext) -> PhaseConfig:
    if ctx.config is None:
        raise ValueError("this command needs a phase: pass --phase <x>")
    return ctx.config


def phase_root(repo: Path, name: str) -> tuple[str | None, dict]:
    raw = phase._raw(repo / ".atm-bd" / f"phase-{name}.toml")
    if isinstance(raw, Refusal):
        raise CommandFailure(raw.message(Hook.START))
    root = raw.get("root")
    return (root if isinstance(root, str) else None), raw


def missing_attach(beads: list[dict], *, root: str, ref: str, error_id: str, remedy: str) -> Finding | None:
    if any(str(bead.get("id", "")).startswith(f"{root}.{ref}-") for bead in beads):
        return None
    return Finding(f"{error_id}: {remedy}", True)


class CoreProfile:
    """Every method's core default."""

    container_stage = "sprint"
    plan_checks = PLAN_CHECKS

    def hook_adapters(self) -> dict:
        return {}

    def install(self, ctx: PhaseContext) -> list[str]:
        parser = argparse.ArgumentParser(prog=f"atm-bd install {ctx.profile}")
        parser.add_argument("--rust", action="store_true")
        parser.add_argument("--ref")
        args = parser.parse_args(ctx.argv)
        plugins.install(ctx.profile, ctx.beads_repo, rust=args.rust, ref=args.ref)
        return []

    def upgrade(self, ctx: PhaseContext, *, from_version: str, to_version: str) -> list[str]:
        return self.install(ctx)

    def start(self, ctx: PhaseContext) -> list[AtmCommand]:
        name, repo = _config(ctx).phase, ctx.beads_repo
        scripts = repo / ".claude" / "skills" / ctx.profile / "scripts"
        routed = bool((manifest := plugins.registry().get(ctx.profile)) and route_table(manifest, ctx.profile))
        commands = [
            atm.hook_command(hook, launcher() if routed else scripts / f"{hook}.py", name, repo)
            for hook in TASK_HOOKS
            if routed or (scripts / f"{hook}.py").is_file()
        ]
        if (scripts / "cron.py").is_file():  # the profile's cron runs every minute until `atm-bd stop`
            commands.append(atm.cron_command(ctx.profile, "0 * * * * *", scripts / "cron.py", name, repo))
        reminder = Path(__file__).with_name("queues_reminder.py")
        commands.append(atm.cron_command("queues-reminder", "0 */15 * * * *", reminder, f"{name}-queues", repo))
        return commands

    def stop(self, ctx: PhaseContext) -> list[AtmCommand]:
        return []  # the core disables the phase's hooks and ends its crons before calling this

    def cancel(self, ctx: PhaseContext, reason: str, *, runner=None) -> None:
        config, repo = _config(ctx), ctx.beads_repo
        root, _ = phase_root(repo, config.phase)
        if not root:
            raise CommandFailure("PHASE_CONFIG_INVALID: phase file needs root")
        bd = Bd(repo, runner=runner)
        beads = bd.phase(config.phase)
        reports = {
            b["id"]
            for b in beads
            if (b.get("metadata") or {}).get("action") == "phase_report" and b.get("status") != "closed"
        }
        if not reports:
            raise CommandFailure("PHASE_REPORT_MISSING: attach the phase-end report before cancelling")
        ids = sorted(
            (b["id"] for b in beads if b.get("status") != "closed" and b["id"] != root and b["id"] not in reports),
            key=len,
            reverse=True,
        )
        if ids:
            bd.run(["close", *ids, "--reason", f"Cancelled: {reason}", "--json"])

    def _plan_checks(self, config, repo, raw, beads, names, error="", branch=None) -> plan_checks.PlanChecks:
        settings = {**(raw.get("plugin") or {}), "root": raw["root"]}
        plan = raw.get("plan")
        index, errors = (
            plan_graph.read_index(repo, plan, branch)
            if isinstance(plan, str) and plan
            else ([], ["phase file needs a plan index path"])
        )
        graph = plan_graph.build_graph(raw["root"], self.container_stage, beads)
        branch_name = config.integration_branch or ""
        return plan_checks.PlanChecks(
            config.phase,
            settings,
            beads,
            branch_name,
            names,
            graph,
            self.container_stage,
            repo,
            plan or "",
            index,
            errors,
            error,
        )

    def validate_plan(self, ctx: PhaseContext, beads: list[dict]) -> list[Finding]:
        config, repo = _config(ctx), ctx.beads_repo
        raw = phase._raw(repo / ".atm-bd" / f"phase-{config.phase}.toml")
        if isinstance(raw, Refusal) or not isinstance(raw.get("root"), str):
            raise CommandFailure(f"PHASE_CONFIG_INVALID: phase-{config.phase}.toml needs root; pour the phase")
        checks = self._plan_checks(config, repo, raw, beads, [])
        checkers = {**CoreProfile.plan_checks, **self.plan_checks}
        return [
            Finding(issue, True) for key, checker in checkers.items() if key != "reviewers" for issue in checker(checks)
        ]

    def validate(self, ctx: PhaseContext) -> list[Finding]:
        config, repo = _config(ctx), ctx.beads_repo
        raw = phase._raw(repo / ".atm-bd" / f"phase-{config.phase}.toml")
        if isinstance(raw, Refusal):
            raise CommandFailure(raw.message())
        if not raw.get("root"):
            return []
        bd = Bd(repo, timeout=START_STOP_COMMAND_TIMEOUT_SECONDS)
        try:
            try:
                initial = bd.phase(config.phase, include_closed=True)
            except BdError as error:
                raise CommandFailure(str(error)) from error
            beads = bd.plan_beads(config.phase, initial, raw["root"])
            members = atm._members(config.team, config.phase, repo, None, None)
            error = "cannot read team roster for QA reviewers" if isinstance(members, Refusal) else ""
            names = (
                []
                if isinstance(members, Refusal)
                else [v for m in members for v in (m.get("name"), m.get("alias")) if v]
            )
            checks = self._plan_checks(config, repo, raw, beads, names, error, config.integration_branch)
            checkers = {**CoreProfile.plan_checks, **self.plan_checks}
            issues = [issue for checker in checkers.values() for issue in checker(checks)]
            warnings = [
                Finding(f"PLAN WARNING: {warning}", False)
                for warning in plan_checks.graph_warnings(config.phase, checks.settings, beads, self.container_stage)
            ]
            try:
                doctor = bd.doctor()
            except BdError:
                doctor = None
            if not isinstance(doctor, dict):
                warnings.append(Finding("PLAN WARNING: bd doctor could not complete", False))
            elif any(isinstance(row, dict) and row.get("status") == "error" for row in doctor.get("checks", [])):
                warnings.append(Finding("PLAN WARNING: bd doctor reported errors", False))
        except CommandFailure:
            raise
        except (TypeError, ValueError, RuntimeError) as error:
            raise CommandFailure(f"PHASE_BEADS_INVALID: plan verification failed: {error}") from error
        if issues:
            raise CommandFailure("PHASE_BEADS_INVALID: " + "; ".join(issues))
        return warnings

    def cron(self, ctx: PhaseContext) -> list[AtmCommand]:
        return []

    def console(self, ctx: PhaseContext) -> int:
        print(f"console: not implemented for {ctx.profile}")
        return 1

    def queues(self, ctx: PhaseContext) -> int:
        """REQ-ABD-0036, ADR-ABD-0011: run the copied default report unless a profile overrides it."""
        from . import queues as baseline

        parser = argparse.ArgumentParser(prog="atm-bd queues")
        location = parser.add_mutually_exclusive_group(required=True)
        location.add_argument("--phase", help="phase; the root comes from .atm-bd/phase-<phase>.toml")
        location.add_argument("--root", help="the phase root bead id")
        parser.add_argument("--all", action="store_true", help="also list not-ready beads with reasons")
        parser.add_argument("--stack", action="store_true", help="also read the phase stack from GitHub")
        parser.add_argument("--json", action="store_true", help="print newly dropped rows as one JSON object")
        parser.add_argument("--min-age", type=int, default=10, help="--json: minutes a row must be old to be reported")
        parser.add_argument("--state-file")
        parser.add_argument("--timeout", type=int, default=30, help="seconds bd may take")
        args = parser.parse_args(["--phase", _config(ctx).phase, *ctx.argv])
        return baseline.main(args, repo_root=ctx.main_repo)

    def session_context(self, ctx: PhaseContext, role: str) -> list[str]:
        path = plugins.role_files(ctx.profile).get(role)
        return [] if path is None else [f"{ctx.profile} active on phase {_config(ctx).phase}; read {path}"]


# ADR-ABD-0010: one core router entry registered once per hook and phase.
def launcher() -> Path:
    """Keep a content-named launcher outside every versioned environment."""
    data = Path(__file__).with_name("route_hook.py").read_bytes()
    helper = (Path(__file__).parent / "skills/atm-beads/scripts/profile-python.py").read_bytes()
    directory = Path.home() / ".local/share/atm-bd" / f"route_hook-{hashlib.sha256(data + helper).hexdigest()[:12]}"
    for name, content in (("route_hook.py", data), ("profile-python.py", helper)):
        target = directory / name
        if not target.exists():
            directory.mkdir(parents=True, exist_ok=True)
            temporary = target.with_name(f".{target.name}.{os.getpid()}")
            temporary.write_bytes(content)
            os.replace(temporary, target)
    return directory / "route_hook.py"
