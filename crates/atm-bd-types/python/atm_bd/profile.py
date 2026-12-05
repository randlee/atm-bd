"""Phase plug-in contract used by start/stop and the shared dev/fix close flow."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from atm_bd_types import Bead, Finding, HookRequest, PhaseConfig, Refusal


@dataclass(frozen=True)
class PhaseContext:
    """Resolved shared inputs passed to every phase profile method."""

    config: PhaseConfig
    plugin: dict[str, object]
    team: str
    beads_repo: Path
    main_repo: Path


class PhaseProfile(Protocol):
    def validate(self, ctx: PhaseContext) -> list[Finding]: ...
    def start(self, ctx: PhaseContext) -> None: ...
    def stop(self, ctx: PhaseContext) -> None: ...


class ClosePolicy(Protocol):
    def verify_dev_evidence(self, req: HookRequest, bead: Bead) -> Refusal | None: ...
