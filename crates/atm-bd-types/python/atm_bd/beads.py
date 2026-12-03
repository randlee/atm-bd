"""Live bead and inbox reads for task hooks."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from atm_bd_types import Bead, ErrorId, Refusal, Stage, Status

from . import COMMAND_TIMEOUT_SECONDS

CommandRunner = Callable[..., subprocess.CompletedProcess[str]]


def unavailable(reason: str, phase: str) -> Refusal:
    return Refusal(ErrorId.CACHE_UNAVAILABLE, phase=phase, reason=reason or "read failed")


def _not_found(message: str) -> bool:
    message = message.lower()
    return "no issue found matching" in message or "no issues found" in message


class BeadReader(Protocol):
    def show(self, bead_id: str) -> Bead | Refusal: ...
    def inbox_counts(self, caller: str) -> tuple[int, int] | Refusal: ...


class BdCli:
    """Read a bead or inbox using bounded local CLI calls."""

    def __init__(self, repo: Path, phase: str, runner: CommandRunner | None = None) -> None:
        self.repo = repo
        self.phase = phase
        self.runner = runner or subprocess.run

    def _run(self, args: list[str]) -> subprocess.CompletedProcess[str] | Refusal:
        try:
            return self.runner(
                args,
                cwd=self.repo,
                capture_output=True,
                text=True,
                timeout=COMMAND_TIMEOUT_SECONDS,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as error:
            return unavailable(str(error), self.phase)

    def show(self, bead_id: str) -> Bead | Refusal:
        result = self._run(["bd", "show", bead_id, "--json"])
        if isinstance(result, Refusal):
            return result
        if result.returncode:
            message = f"{result.stderr}\n{result.stdout}".lower()
            if _not_found(message):
                return Refusal(ErrorId.BEAD_NOT_FOUND, bead=bead_id)
            return unavailable(result.stderr.strip(), self.phase)
        try:
            rows = json.loads(result.stdout)
            if not isinstance(rows, list) or not rows or not isinstance(rows[0], dict):
                return unavailable("bd show returned an invalid bead", self.phase)
            row = rows[0]
            metadata = row.get("metadata") or {}
            status = Status.parse(str(row.get("status", "")))
            if status is None:
                return unavailable(f"bd show returned unknown status {row.get('status')!r}", self.phase)
            stage = Stage.OTHER
            for label in row.get("labels", []):
                if isinstance(label, str) and label.startswith("stage:"):
                    stage = Stage.parse(label.removeprefix("stage:"))
                    break
            return Bead(
                id=str(row["id"]),
                status=status,
                stage=stage,
                assignee=row.get("assignee"),
                open_blockers=[],
                blocks_ids=[],
                branch=row.get("branch"),
                stack_bead=row.get("stack_bead"),
                sprint=metadata.get("sprint_bead"),
                phase=metadata.get("phase_bead"),
                checked_bead=metadata.get("checked_bead"),
                stack=None,
            )
        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
            return unavailable(str(error), self.phase)

    def inbox_counts(self, caller: str) -> tuple[int, int] | Refusal:
        counts = []
        for selector in ("--unread", "--pending-ack"):
            result = self._run(["atm", "list", caller, selector, "--json"])
            if isinstance(result, Refusal):
                return result
            if result.returncode:
                return unavailable(result.stderr.strip(), self.phase)
            try:
                data = json.loads(result.stdout)
                if not isinstance(data, dict):
                    return unavailable(f"atm list returned non-object JSON: {data!r}", self.phase)
                counts.append(int(data.get("count", len(data.get("rows", [])))))
            except (json.JSONDecodeError, TypeError, ValueError) as error:
                return unavailable(str(error), self.phase)
        return counts[0], counts[1]
