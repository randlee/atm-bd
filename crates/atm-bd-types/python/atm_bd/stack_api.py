"""Shared stack-ledger writes used by Lite templates and callers."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import NoReturn, cast

from atm_bd_types import ErrorId, Layer, Refusal

from . import COMMAND_TIMEOUT_SECONDS, layer
from .command import run as run_command


class StackAppendError(RuntimeError):
    """A typed, actionable refusal to update a stack ledger."""

    def __init__(self, refusal: Refusal) -> None:
        self.refusal = refusal
        super().__init__(refusal.message())


def _refuse(refusal: Refusal) -> NoReturn:
    raise StackAppendError(refusal)


def _unavailable(reason: str, remedy: str) -> Refusal:
    return Refusal(
        ErrorId.CACHE_UNAVAILABLE,
        phase="stack",
        reason=reason or "bd command failed",
        remedy=remedy,
    )


def append_layer(
    stack_bead: str,
    branch: str,
    head: str,
    pr: int,
    *,
    repo: Path | None = None,
) -> Layer:
    """Append one PR layer to a stack bead and return the recorded layer."""
    working_dir = (Path.cwd() if repo is None else repo).resolve()
    remedy = "Check the stack bead and ledger, then retry atm-bd stack append."
    read = run_command(
        ["bd", "show", stack_bead, "--json"],
        cwd=working_dir,
        phase="stack",
        error_id=ErrorId.CACHE_UNAVAILABLE,
        timeout=COMMAND_TIMEOUT_SECONDS,
    )
    if isinstance(read, Refusal):
        refusal = cast(Refusal, read)
        _refuse(
            Refusal(
                refusal.id,
                phase="stack",
                reason=refusal.message(),
                remedy=remedy,
            )
        )
    if read.returncode:
        detail = f"{read.stderr}\n{read.stdout}".lower()
        if "no issue found matching" in detail or "no issues found" in detail:
            _refuse(
                Refusal(
                    ErrorId.BEAD_NOT_FOUND,
                    bead=stack_bead,
                    remedy="Create or correct the stack bead, then retry atm-bd stack append.",
                )
            )
        _refuse(_unavailable(read.stderr.strip() or read.stdout.strip(), remedy))
    try:
        rows = json.loads(read.stdout)
        if not isinstance(rows, list) or not rows or not isinstance(rows[0], dict):
            raise ValueError("bd show returned no stack bead row")
        metadata = rows[0].get("metadata")
        if not isinstance(metadata, dict):
            raise TypeError("stack bead metadata must be an object")
        trunk = metadata.get("trunk")
        if not isinstance(trunk, str) or not trunk.strip():
            _refuse(
                Refusal(
                    ErrorId.PHASE_CONFIG_INVALID,
                    cause=f"stack bead {stack_bead} has no trunk",
                    remedy="Set metadata.trunk on the stack bead, then retry atm-bd stack append.",
                )
            )
        layers = metadata.get("layers", [])
        if not isinstance(layers, list) or any(not isinstance(item, dict) for item in layers):
            raise ValueError("stack bead metadata.layers must be an array of objects")
        if any(item.get("branch") == branch for item in layers):
            _refuse(
                Refusal(
                    ErrorId.STACK_NOT_RECORDED,
                    branch=branch,
                    remedy=f"Choose a new branch or remove its existing {branch!r} layer, then retry.",
                )
            )
        base = (layers[-1].get("branch") if layers else None) or trunk
        if not isinstance(base, str) or not base.strip():
            _refuse(
                Refusal(
                    ErrorId.PHASE_CONFIG_INVALID,
                    cause=f"stack bead {stack_bead} has no usable trunk or top-layer branch",
                    remedy="Set metadata.trunk and repair the last layer branch, then retry atm-bd stack append.",
                )
            )
        recorded = {"branch": branch, "head": head, "pr": pr, "base": base}
        metadata["layers"] = [*layers, recorded]
    except (json.JSONDecodeError, TypeError, ValueError, KeyError) as error:
        _refuse(_unavailable(f"invalid stack bead metadata: {error}", remedy))

    env = os.environ.copy()
    if env.get("ATM_IDENTITY"):
        env["BEADS_ACTOR"] = env["ATM_IDENTITY"]
    written = run_command(
        ["bd", "update", stack_bead, "--metadata", json.dumps(metadata, separators=(",", ":"))],
        cwd=working_dir,
        phase="stack",
        error_id=ErrorId.CACHE_UNAVAILABLE,
        timeout=COMMAND_TIMEOUT_SECONDS,
        env=env,
    )
    if isinstance(written, Refusal):
        refusal = cast(Refusal, written)
        _refuse(
            Refusal(
                refusal.id,
                phase="stack",
                reason=refusal.message(),
                remedy=remedy,
            )
        )
    if written.returncode:
        _refuse(_unavailable(written.stderr.strip() or written.stdout.strip(), remedy))
    return layer(branch, head, pr, base)
