"""The core default of every PhaseProfile method: a profile subclasses CoreProfile and overrides what differs."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from atm_bd_types import (
    AtmCommand,
    Finding,
    PhaseConfig,
    PhaseContext,
    PhaseProfile,
    Queues,
)

from . import atm, phase, plugins
from .plan_checks import PlanChecks, check_branch, check_index, check_model, check_reviewers, check_stack

TASK_HOOKS = ("task.close", "task.assign", "task.start")

__all__ = ["CoreProfile", "PhaseContext", "PhaseProfile", "context"]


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


class CoreProfile:
    """Every method's core default."""

    container_stage = "sprint"

    def plan_check_1(self, checks: PlanChecks) -> list[str]:
        return check_model(checks) + check_index(checks, 1)

    def plan_check_2(self, checks: PlanChecks) -> list[str]:
        return check_index(checks, 2)

    def plan_check_3(self, checks: PlanChecks) -> list[str]:
        return check_index(checks, 3)

    def plan_check_4(self, checks: PlanChecks) -> list[str]:
        return check_branch(checks)

    def plan_check_5(self, checks: PlanChecks) -> list[str]:
        return check_index(checks, 5)

    def plan_check_6(self, checks: PlanChecks) -> list[str]:
        return check_stack(checks)

    def plan_check_7(self, checks: PlanChecks) -> list[str]:
        return check_reviewers(checks)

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

    def validate(self, ctx: PhaseContext) -> list[Finding]:
        return []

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
