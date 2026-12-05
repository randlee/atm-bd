"""atm-bd-lite phase profile shipped with the atm-bd wheel."""

from __future__ import annotations

from atm_bd.profile import PhaseContext
from atm_bd_types import Finding


class PhaseProfile:
    """Lite has no extra phase state beyond atm-bd's hook and cron registrations."""

    def validate(self, _ctx: PhaseContext) -> list[Finding]:
        return []

    def start(self, _ctx: PhaseContext) -> None:
        pass

    def stop(self, _ctx: PhaseContext) -> None:
        pass
