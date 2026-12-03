"""Policy contract used by the shared dev/fix close flow."""

from __future__ import annotations

from typing import Protocol

from atm_bd_types import Bead, HookRequest, Refusal


class PhaseProfile(Protocol):
    def verify_dev_evidence(self, req: HookRequest, bead: Bead) -> Refusal | None: ...
