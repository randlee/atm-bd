"""atm-bd-lite phase profile shipped with the atm-bd wheel."""

from __future__ import annotations

import shutil
from pathlib import Path

from atm_bd import atm, phase
from atm_bd.bd import Bd
from atm_bd.cron_collect import assign_actions
from atm_bd.cron_errors import CommandFailure
from atm_bd.profile import CoreProfile, PhaseContext, missing_attach
from atm_bd_types import AtmCommand, ErrorId, Finding, Refusal

HOOK_SCRIPTS = {
    "task.assign": "atm-bd-task-assign-hook.py",
    "task.start": "atm-bd-task-start-hook.py",
    "task.close": "atm-bd-task-hook.py",
}

# Required external skills from synaptic-canvas packages/sc-gh-stack.
REQUIRED_SKILLS = ("sc-gh-stack", "sc-gh-stack-view")
SKILL_INSTALL = "python3 tools/sc-install.py install sc-gh-stack --dest {dest}"


def _install_skills_in_harnesses(repo: Path) -> None:
    # Work around sc-install's missing multi-harness destination support: https://github.com/randlee/synaptic-canvas/issues/158
    source = repo / ".claude" / "skills"
    for skill in REQUIRED_SKILLS:
        for harness in (".codex", ".cursor"):
            shutil.copytree(
                source / skill,
                repo / harness / "skills" / skill,
                dirs_exist_ok=True,
                copy_function=lambda src, dst: dst if Path(dst).exists() else shutil.copy2(src, dst),
            )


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
    _install_skills_in_harnesses(repo)


class PhaseProfile(CoreProfile):
    """Lite differs from the core in its hook and cron script names and its required external skills."""

    def install(self, ctx: PhaseContext) -> list[str]:
        require_skills(ctx.beads_repo)
        return super().install(ctx)

    def validate(self, ctx: PhaseContext) -> list[Finding]:
        require_skills(ctx.beads_repo)
        findings = super().validate(ctx)
        assert ctx.config is not None
        raw = phase._raw(ctx.beads_repo / ".atm-bd" / f"phase-{ctx.config.phase}.toml")
        if isinstance(raw, dict) and (root := raw.get("root")):
            finding = missing_attach(
                Bd(ctx.beads_repo).phase(ctx.config.phase, include_closed=True),
                root=root,
                ref="end",
                error_id="PHASE_END_MISSING",
                remedy="run sc-compose bead attach --request <phase-end-request.json> --json to pour lite-phase-end",
            )
            if finding:
                findings.append(finding)
        return findings

    def validate_plan(self, ctx: PhaseContext, beads: list[dict]) -> list[Finding]:
        findings = super().validate_plan(ctx, beads)
        assert ctx.config is not None
        raw = phase._raw(ctx.beads_repo / ".atm-bd" / f"phase-{ctx.config.phase}.toml")
        if isinstance(raw, dict) and (root := raw.get("root")):
            finding = missing_attach(
                beads,
                root=root,
                ref="end",
                error_id="PHASE_END_MISSING",
                remedy="run sc-compose bead attach --request <phase-end-request.json> --json to pour lite-phase-end",
            )
            if finding:
                findings.append(finding)
        return findings

    def queue_warnings(self, ctx: PhaseContext) -> list[str]:
        assert ctx.config is not None
        repo, phase = ctx.beads_repo, ctx.config.phase
        envelope = {"team": ctx.team, "caller": {"identity": ctx.identity}}
        templates = repo / ".atm-bd/atm-bd-lite"
        _, skips = assign_actions(
            envelope,
            Bd(repo).ready(phase),
            templates,
            "atm-bd-lite.cron",
            extra_values=lambda _bead: {"templates": ".atm-bd/atm-bd-lite/templates"},
        )
        return [skip["body"] for skip in skips]

    def start(self, ctx: PhaseContext) -> list[AtmCommand]:
        assert ctx.config is not None
        phase, repo = ctx.config.phase, ctx.beads_repo
        scripts = repo / ".claude" / "skills" / ctx.profile / "scripts"
        commands = [atm.hook_command(hook, scripts / script, phase, repo) for hook, script in HOOK_SCRIPTS.items()]
        return [*commands, atm.cron_command("lite", "0 * * * * *", scripts / "atm-bd-cron.py", phase, repo)]
