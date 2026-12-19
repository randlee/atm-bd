"""atm-bd-lite phase profile shipped with the atm-bd wheel."""

from __future__ import annotations

from pathlib import Path

from atm_bd import atm, phase
from atm_bd.bd import Bd
from atm_bd.cron_errors import CommandFailure
from atm_bd.profile import CoreProfile, PhaseContext, launcher, missing_attach
from atm_bd_types import ErrorId, Finding, Refusal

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

    def hook_adapters(self) -> dict:
        from .hook_adapter import adapters

        root = Path(__file__).parent / "assets/skills/atm-bd-lite"
        return adapters(root if root.is_dir() else Path(__file__).resolve().parents[4] / "plugins/atm-bd-lite")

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

    def start(self, ctx: PhaseContext) -> list[list[str]]:
        commands = super().start(ctx)
        cron = atm.cron_command("lite", "0 * * * * *", launcher(), ctx.config.phase, ctx.beads_repo)
        cron.extend(["--arg", "atm_bd_lite/assets/skills/atm-bd-lite/scripts/atm-bd-cron-impl.py"])
        return [*commands, cron]
