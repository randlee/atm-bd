"""atm-bd-lite phase profile shipped with the atm-bd wheel."""

from __future__ import annotations

import json
import re
from pathlib import Path

import atm_bd
import atm_bd_types as types
from atm_bd_types import Action, Finding, Hook, Params, PhaseContext, PhaseCron, PhaseFacts, PhaseHook, Refusal


class PhaseProfile:
    """Lite's implementation of the atm-bd-types PhaseProfile contract."""

    def name(self) -> str:
        return "lite"

    def skill(self) -> str:
        return "atm-bd-lite"

    def assets(self) -> Path:
        return Path(atm_bd.__file__).parent / "assets"

    def roles(self) -> dict[str, str]:
        return {"qa": "skills/atm-bd-lite/roles/quality-mgr.atm-bd.md"}

    def languages(self) -> list[str]:
        return []

    def hooks(self) -> list[PhaseHook]:
        return [
            PhaseHook(Hook.TASK_ASSIGN, "atm-bd-task-assign-hook", 2500),
            PhaseHook(Hook.TASK_START, "atm-bd-task-start-hook", 2500),
            PhaseHook(Hook.TASK_CLOSE, "atm-bd-task-hook", 2500),
        ]

    def crons(self) -> list[PhaseCron]:
        return [PhaseCron("lite", "0 * * * * *", "atm-bd-cron", "atm cron stop lite")]

    def validate(self, _ctx: PhaseContext) -> list[Finding]:
        """Lite has no extra phase state beyond atm-bd's hook and cron registrations."""
        return []

    def start(self, _ctx: PhaseContext) -> None:
        pass

    def stop(self, _ctx: PhaseContext) -> None:
        pass

    def install(self, _repo: Path) -> Refusal | None:
        return None

    def verify_dev_evidence(self, _ctx: PhaseContext, req: types.HookRequest, bead: types.Bead) -> types.Refusal | None:
        report = req.close_report or ""
        blocks = re.findall(r"```(?:json)?\s*(.*?)\s*```", report, re.DOTALL)
        layers = []
        for block in blocks:
            try:
                value = json.loads(block)
            except json.JSONDecodeError:
                continue
            if isinstance(value, dict) and "layer" in value:
                layers.append(value)
        if len(layers) != 1:
            return types.Refusal(types.ErrorId.STACK_NOT_RECORDED, branch=bead.branch or "")
        layer = layers[0]
        if (
            set(layer) != {"layer", "base", "head"}
            or type(layer["layer"]) is not int
            or layer["layer"] < 1
            or not isinstance(layer["base"], str)
            or not re.fullmatch(r"[0-9a-f]{40}", layer["head"] if isinstance(layer["head"], str) else "")
        ):
            return types.Refusal(types.ErrorId.STACK_NOT_RECORDED, branch=bead.branch or "")
        return None

    def decide(self, facts: PhaseFacts, params: Params) -> list[Action]:
        from .cron import decide

        return decide(facts, params)

    def commands(self) -> list[tuple[str, str]]:
        return []

    def run_command(self, name: str, _argv: list[str]) -> int:
        raise ValueError(f"atm-bd-lite provides no command {name!r}")
