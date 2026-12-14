"""The core default of every PhaseProfile method: a profile subclasses CoreProfile and overrides what differs."""

from __future__ import annotations

import argparse
import os
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from atm_bd_types import (
    AtmCommand,
    Finding,
    PhaseConfig,
    PhaseContext,
    PhaseProfile,
    Queues,
)

from . import START_STOP_COMMAND_TIMEOUT_SECONDS, atm, phase, plugins
from .bd import Bd, BdError
from .cron_errors import CommandFailure
from .plan_checks import check_graph, check_index

TASK_HOOKS = ("task.close", "task.assign", "task.start")
PLAN_CHECKS = {
    "model": lambda checks: check_graph(checks) + check_index(checks, 1) + _ported_checks(checks, "model"),
    "index-missing": lambda checks: check_index(checks, 2) + _ported_checks(checks, "index-missing"),
    "index-extra": lambda checks: check_index(checks, 3) + _ported_checks(checks, "index-extra"),
    "branch": lambda checks: _ported_checks(checks, "branch"),
    "index-dependencies": lambda checks: check_index(checks, 5) + _ported_checks(checks, "index-dependencies"),
    "stack": lambda checks: _ported_checks(checks, "stack"),
    "reviewers": lambda checks: _ported_checks(checks, "reviewers"),
}

__all__ = ["CoreProfile", "PhaseContext", "PhaseProfile", "context"]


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


def _config(ctx: PhaseContext) -> PhaseConfig:
    if ctx.config is None:
        raise ValueError("this command needs a phase: pass --phase <x>")
    return ctx.config


def missing_attach(beads: list[dict], *, root: str, ref: str, error_id: str, remedy: str) -> Finding | None:
    if any(str(bead.get("id", "")).startswith(f"{root}.{ref}-") for bead in beads):
        return None
    return Finding(f"{error_id}: {remedy}", True)


def _ported_checks(checks, kind: str) -> list[str]:
    from . import validate_plan

    config: validate_plan.plan_io.PhaseConfig = {
        "root": checks.settings["root"],
        "integration_branch": checks.branch,
        "plan": checks.plan,
        "lead": "",
    }
    rows: list[validate_plan.plan_io.PlanRow] = [
        {"sprint": row["sprint"], "depends_on": row.get("depends_on", [])} for row in checks.index
    ]
    problems = []
    validator = validate_plan.Beads(validate_plan.bead_rows(checks.beads), None, checks.phase, stage=checks.stage)
    validate_plan.check(validator, config, rows, problems, False, checks.repo, checks.reviewers, only=kind)
    return [f"{item}; correct the bead or plan and rerun atm-bd verify" for item in problems]


class CoreProfile:
    """Every method's core default."""

    container_stage = "sprint"
    plan_checks = PLAN_CHECKS

    def install(self, ctx: PhaseContext) -> list[str]:
        parser = argparse.ArgumentParser(prog=f"atm-bd install {ctx.profile}")
        parser.add_argument("--rust", action="store_true")
        parser.add_argument("--ref")
        parser.add_argument("--force", action="store_true")
        args = parser.parse_args(ctx.argv)
        plugins.install(ctx.profile, ctx.beads_repo, rust=args.rust, ref=args.ref, force=args.force)
        if args.force:
            plugins.install_shared_assets(ctx.beads_repo, ctx.profile, force=True)
        return []

    def upgrade(self, ctx: PhaseContext, *, from_version: str, to_version: str) -> list[str]:
        return self.install(ctx)

    def start(self, ctx: PhaseContext) -> list[AtmCommand]:
        name, repo = _config(ctx).phase, ctx.beads_repo
        scripts = repo / ".claude" / "skills" / ctx.profile / "scripts"
        commands = [
            atm.hook_command(hook, scripts / f"{hook}.py", name, repo)
            for hook in TASK_HOOKS
            if (scripts / f"{hook}.py").is_file()
        ]
        if (scripts / "cron.py").is_file():  # the profile's cron runs every minute until `atm-bd stop`
            commands.append(atm.cron_command(ctx.profile, "0 * * * * *", scripts / "cron.py", name, repo))
        return commands

    def stop(self, ctx: PhaseContext) -> list[AtmCommand]:
        return []  # the core disables the phase's hooks and ends its crons before calling this

    def validate_plan(self, ctx: PhaseContext, beads: list[dict]) -> list[Finding]:
        from atm_bd_types import Refusal

        from .plan_checks import PlanChecks
        from .plan_graph import build_graph, read_index

        config, repo = _config(ctx), ctx.beads_repo
        raw = phase._raw(repo / ".atm-bd" / f"phase-{config.phase}.toml")
        if isinstance(raw, Refusal) or not isinstance(raw.get("root"), str):
            raise CommandFailure(f"PHASE_CONFIG_INVALID: phase-{config.phase}.toml needs root; pour the phase")
        settings = {**(raw.get("plugin") or {}), "root": raw["root"]}
        plan = raw.get("plan") or ""
        index, errors = read_index(repo, plan) if plan else ([], ["phase file needs a plan index path"])
        graph = build_graph(raw["root"], self.container_stage, beads)
        checks = PlanChecks(
            config.phase,
            settings,
            beads,
            config.integration_branch or "",
            [],
            graph,
            self.container_stage,
            repo,
            plan,
            index,
            errors,
        )
        checkers = {**CoreProfile.plan_checks, **self.plan_checks}
        issues = [issue for key, checker in checkers.items() if key != "reviewers" for issue in checker(checks)]
        return [Finding(issue, True) for issue in issues]

    def validate(self, ctx: PhaseContext) -> list[Finding]:
        from atm_bd_types import Refusal

        from .plan_checks import PlanChecks, graph_warnings
        from .plan_graph import build_graph, read_index

        config, repo = _config(ctx), ctx.beads_repo
        raw = phase._raw(repo / ".atm-bd" / f"phase-{config.phase}.toml")
        if isinstance(raw, Refusal):
            raise CommandFailure(raw.message())
        if not raw.get("root"):
            return []
        settings = {**(raw.get("plugin") or {}), "root": raw["root"]}
        try:
            try:
                initial = Bd(repo, timeout=START_STOP_COMMAND_TIMEOUT_SECONDS).phase(config.phase, include_closed=True)
            except BdError as error:
                raise CommandFailure(str(error)) from error
            beads = Bd(repo, timeout=START_STOP_COMMAND_TIMEOUT_SECONDS).plan_beads(
                config.phase, initial, settings["root"]
            )
            members = atm._members(config.team, config.phase, repo, None, None)
            error = "cannot read team roster for QA reviewers" if isinstance(members, Refusal) else ""
            names = (
                []
                if isinstance(members, Refusal)
                else [v for m in members for v in (m.get("name"), m.get("alias")) if v]
            )
            graph = build_graph(settings["root"], self.container_stage, beads)
            plan = raw.get("plan")
            index, errors = (
                read_index(repo, plan, config.integration_branch)
                if isinstance(plan, str) and plan
                else ([], ["phase file needs a plan index path"])
            )
            checks = PlanChecks(
                config.phase,
                settings,
                beads,
                config.integration_branch or "",
                names,
                graph,
                self.container_stage,
                repo,
                plan or "",
                index,
                errors,
                error,
            )
            checkers = {**CoreProfile.plan_checks, **self.plan_checks}
            issues = [issue for checker in checkers.values() for issue in checker(checks)]
            if checks.reviewer_error:
                issues.append(f"{checks.reviewer_error}; check the ATM team and retry")
            warnings = [
                Finding(f"PLAN WARNING: {warning}", False)
                for warning in graph_warnings(config.phase, settings, beads, self.container_stage)
            ]
            try:
                doctor = Bd(repo, timeout=START_STOP_COMMAND_TIMEOUT_SECONDS).doctor()
            except BdError as error:
                raise CommandFailure(
                    f"PHASE_BEADS_INVALID: bd doctor: {error}; run bd doctor and fix its errors"
                ) from error
            if (
                not isinstance(doctor, dict)
                or not isinstance(doctor.get("checks"), list)
                or doctor.get("overall_ok") is not True
                or any(isinstance(row, dict) and row.get("status") == "error" for row in doctor["checks"])
            ):
                raise CommandFailure("PHASE_BEADS_INVALID: bd doctor: did not pass; run bd doctor and fix its errors")
        except CommandFailure:
            raise
        except (TypeError, ValueError, RuntimeError) as error:
            raise CommandFailure(f"PHASE_BEADS_INVALID: plan verification failed: {error}") from error
        if issues:
            raise CommandFailure("PHASE_BEADS_INVALID: " + "; ".join(issues))
        return warnings

    def cron(self, ctx: PhaseContext) -> list[AtmCommand]:
        return []

    def queues(self, ctx: PhaseContext) -> Queues:
        return Queues([], [], [], [], [])

    def console(self, ctx: PhaseContext) -> int:
        print(f"console: not implemented for {ctx.profile}")
        return 1

    def session_context(self, ctx: PhaseContext, role: str) -> list[str]:
        path = plugins.role_files(ctx.profile).get(role)
        return [] if path is None else [f"{ctx.profile} active on phase {_config(ctx).phase}; read {path}"]
