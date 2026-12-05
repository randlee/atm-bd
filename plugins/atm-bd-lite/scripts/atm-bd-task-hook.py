#!/usr/bin/env -S uv run --quiet --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["atm-bd-types==0.4.0"]
# ///
"""Lite policy for the shared dev/fix task.close hook."""

TIMEOUT_MS = 2500

import json
import re

from atm_bd_bootstrap import ensure_atm_bd

if __name__ == "__main__" and not ensure_atm_bd(hook=True):
    raise SystemExit(0)

import atm_bd_types as types


class LiteProfile:
    def verify_dev_evidence(
        self, req: types.HookRequest, bead: types.Bead
    ) -> types.Refusal | None:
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
            return types.Refusal(
                types.ErrorId.STACK_NOT_RECORDED, branch=bead.branch or ""
            )
        layer = layers[0]
        if (
            set(layer) != {"layer", "base", "head"}
            or type(layer["layer"]) is not int
            or layer["layer"] < 1
            or not isinstance(layer["base"], str)
            or not re.fullmatch(
                r"[0-9a-f]{40}", layer["head"] if isinstance(layer["head"], str) else ""
            )
        ):
            return types.Refusal(
                types.ErrorId.STACK_NOT_RECORDED, branch=bead.branch or ""
            )
        return None


def main() -> None:
    from atm_bd.hook import run

    print(run(LiteProfile()))


if __name__ == "__main__":
    main()
