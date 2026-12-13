"""atm-bd-lite phase profile shipped with the atm-bd wheel."""

from __future__ import annotations

from pathlib import Path

from atm_bd import atm
from atm_bd.bd import Bd
from atm_bd.cli import CommandFailure
from atm_bd.cron_collect import assign_actions
from atm_bd.profile import CoreProfile, PhaseContext
from atm_bd_types import AtmCommand, ErrorId, Finding, Refusal

HOOK_SCRIPTS = {
    "task.assign": "atm-bd-task-assign-hook.py",
    "task.start": "atm-bd-task-start-hook.py",
    "task.close": "atm-bd-task-hook.py",
}

# Required external skills from synaptic-canvas packages/sc-gh-stack (its README "Install / Uninstall"); never copied.
REQUIRED_SKILLS = ("sc-gh-stack", "sc-gh-stack-view")
SKILL_INSTALL = "python3 tools/sc-install.py install sc-gh-stack --dest {dest}"


def require_skills(repo: Path) -> None:
    """Refuse with PLUGIN_UNAVAILABLE plus synaptic-canvas's install command when a required skill is missing."""
    paths = [repo / ".claude" / "skills" / name / "SKILL.md" for name in REQUIRED_SKILLS]
    missing = ", ".join(str(path) for path in paths if not path.is_file())
    if missing:
        refusal = Refusal(ErrorId.PLUGIN_UNAVAILABLE, plugin="atm-bd-lite", reason=f"missing {missing}")
        remedy = SKILL_INSTALL.format(dest=repo / ".claude")
        raise CommandFailure(
            f"{refusal.message()}. Remedy: in a clone of https://github.com/randlee/synaptic-canvas run `{remedy}`, then retry."
        )


class PhaseProfile(CoreProfile):
    """Lite differs from the core in its hook and cron script names and its required external skills."""

    def install(self, ctx: PhaseContext) -> list[str]:
        require_skills(ctx.beads_repo)
        return super().install(ctx)

    def validate(self, ctx: PhaseContext) -> list[Finding]:
        require_skills(ctx.beads_repo)
        return super().validate(ctx)

    def queue_warnings(self, ctx: PhaseContext) -> list[str]:
        assert ctx.config is not None
        repo, phase = ctx.beads_repo, ctx.config.phase
        envelope = {"team": ctx.team, "caller": {"identity": ctx.identity}}
        _, skips = assign_actions(
            envelope,
            Bd(repo).ready(phase),
            repo / ".claude" / "skills" / ctx.profile,
            "atm-bd-lite.cron",
        )
        return [skip["body"] for skip in skips]

    def start(self, ctx: PhaseContext) -> list[AtmCommand]:
        assert ctx.config is not None
        phase, repo = ctx.config.phase, ctx.beads_repo
        scripts = repo / ".claude" / "skills" / ctx.profile / "scripts"
        commands = [atm.hook_command(hook, scripts / script, phase, repo) for hook, script in HOOK_SCRIPTS.items()]
        return [*commands, atm.cron_command("lite", "0 * * * * *", scripts / "atm-bd-cron.py", phase, repo)]
