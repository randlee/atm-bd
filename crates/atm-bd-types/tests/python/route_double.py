"""Controlled route and ATM hook-module contract shared by tests."""

from atm_bd.hook_contract import ATM_HOOK_MODULE_CONTRACT, atm_envelope
from atm_bd.models import PhaseVars
from atm_bd_types import HookReply

__all__ = ["ATM_HOOK_MODULE_CONTRACT", "atm_envelope"]


class SampleVars(PhaseVars):
    finding: str

    def ids(self) -> list[str]:
        return [self.finding]


def run(req, variables, beads):
    return HookReply.not_applicable()


REQUEST = {"hook": "task.close"}
BEADS = {"p-phase-x.1": {"id": "p-phase-x.1"}}
