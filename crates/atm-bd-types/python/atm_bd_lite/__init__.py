"""atm-bd-lite phase profile shipped with the atm-bd wheel."""

from __future__ import annotations

from atm_bd import atm
from atm_bd.profile import CoreProfile, PhaseContext
from atm_bd_types import AtmCommand

HOOK_SCRIPTS = {
    "task.assign": "atm-bd-task-assign-hook.py",
    "task.start": "atm-bd-task-start-hook.py",
    "task.close": "atm-bd-task-hook.py",
}


class PhaseProfile(CoreProfile):
    """Lite differs from the core only in the names of its hook and cron scripts."""

    def start(self, ctx: PhaseContext) -> list[AtmCommand]:
        assert ctx.config is not None
        phase, repo = ctx.config.phase, ctx.beads_repo
        scripts = repo / ".claude" / "skills" / ctx.profile / "scripts"
        commands = [atm.hook_command(hook, scripts / script, phase, repo) for hook, script in HOOK_SCRIPTS.items()]
        return [*commands, atm.cron_command("lite", "0 * * * * *", scripts / "atm-bd-cron.py", phase, repo)]
