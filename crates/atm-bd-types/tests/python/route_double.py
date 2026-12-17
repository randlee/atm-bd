"""Controlled sample route shared by contract and router tests."""

from atm_bd.models import PhaseVars
from atm_bd_types import HookReply


class SampleVars(PhaseVars):
    finding: str

    def ids(self) -> list[str]:
        return [self.finding]


def run(req, variables, beads):
    return HookReply.not_applicable()


REQUEST = {"hook": "task.close"}
BEADS = {"p-phase-x.1": {"id": "p-phase-x.1"}}
