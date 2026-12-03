"""Live bd adapter for hooks."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, Protocol

from atm_bd_types import Bead, ErrorId, Refusal, Stage, Status

TIMEOUT = 2.5


def _refusal(reason: str, phase: str) -> Refusal:
    return Refusal(ErrorId.CACHE_UNAVAILABLE, phase=phase, reason=reason or "bd read failed")


def _status(value: str) -> Status | None:
    status = Status.parse(value)
    return status


def _stage(row: dict[str, Any]) -> Stage:
    for label in row.get("labels", []):
        if isinstance(label, str) and label.startswith("stage:"):
            return Stage.parse(label.removeprefix("stage:"))
    return Stage.OTHER


class BeadReader(Protocol):
    def show(self, bead_id: str) -> Bead | Refusal: ...
    def dep_tree(self, bead_id: str) -> list[dict[str, Any]] | Refusal: ...
    def metadata(self, bead_id: str) -> dict[str, Any] | Refusal: ...
    def set_phase_bead(self, bead_id: str, root: str) -> Refusal | None: ...
    def inbox_counts(self, caller: str) -> tuple[int, int] | Refusal: ...


class BdCli:
    """Read one bead from the local bd database under the hook timeout."""

    def __init__(self, repo: Path, phase: str) -> None:
        self.repo = repo
        self.phase = phase

    def show(self, bead_id: str) -> Bead | Refusal:
        try:
            result = subprocess.run(
                ["bd", "show", bead_id, "--json"],
                cwd=self.repo,
                capture_output=True,
                text=True,
                timeout=TIMEOUT,
                check=False,
            )
            if result.returncode:
                message = f"{result.stderr}\n{result.stdout}".lower()
                if "no issue found matching" in message or "no issues found" in message:
                    return Refusal(ErrorId.BEAD_NOT_FOUND, bead=bead_id)
                return _refusal(result.stderr.strip(), self.phase)
            rows = json.loads(result.stdout)
            if not isinstance(rows, list) or not rows or not isinstance(rows[0], dict):
                return _refusal("bd show returned an invalid bead", self.phase)
            row = rows[0]
            metadata = row.get("metadata") or {}
            status = _status(str(row.get("status", "")))
            if status is None:
                return _refusal(f"bd show returned unknown status {row.get('status')!r}", self.phase)
            return Bead(
                id=str(row["id"]),
                status=status,
                stage=_stage(row),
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
        except (OSError, subprocess.SubprocessError, json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
            return _refusal(str(error), self.phase)

    def dep_tree(self, bead_id: str) -> list[dict[str, Any]] | Refusal:
        try:
            result = subprocess.run(
                ["bd", "dep", "tree", bead_id, "--max-depth", "50", "--json"],
                cwd=self.repo,
                capture_output=True,
                text=True,
                timeout=TIMEOUT,
                check=False,
            )
            if result.returncode:
                message = f"{result.stderr}\n{result.stdout}".lower()
                if "no issue found matching" in message or "no issues found" in message:
                    return Refusal(ErrorId.BEAD_NOT_FOUND, bead=bead_id)
                return _refusal(result.stderr.strip(), self.phase)
            value = json.loads(result.stdout)
            if not isinstance(value, list) or any(not isinstance(row, dict) for row in value):
                return _refusal("bd dep tree returned invalid rows", self.phase)
            return value
        except (OSError, subprocess.SubprocessError, json.JSONDecodeError, TypeError) as error:
            return _refusal(str(error), self.phase)

    def metadata(self, bead_id: str) -> dict[str, Any] | Refusal:
        try:
            result = subprocess.run(
                ["bd", "show", bead_id, "--json"],
                cwd=self.repo,
                capture_output=True,
                text=True,
                timeout=TIMEOUT,
                check=False,
            )
            if result.returncode:
                message = f"{result.stderr}\n{result.stdout}".lower()
                if "no issue found matching" in message or "no issues found" in message:
                    return Refusal(ErrorId.BEAD_NOT_FOUND, bead=bead_id)
                return _refusal(result.stderr.strip(), self.phase)
            rows = json.loads(result.stdout)
            metadata = rows[0].get("metadata") if isinstance(rows, list) and rows else None
            return metadata if isinstance(metadata, dict) else {}
        except (OSError, subprocess.SubprocessError, json.JSONDecodeError, TypeError, IndexError) as error:
            return _refusal(str(error), self.phase)

    def inbox_counts(self, caller: str) -> tuple[int, int] | Refusal:
        counts = []
        for selector in ("--unread", "--pending-ack"):
            try:
                result = subprocess.run(
                    ["atm", "list", caller, selector, "--json"],
                    cwd=self.repo,
                    capture_output=True,
                    text=True,
                    timeout=TIMEOUT,
                    check=False,
                )
                if result.returncode:
                    return _refusal(result.stderr.strip(), self.phase)
                data = json.loads(result.stdout)
                counts.append(int(data.get("count", len(data.get("rows", [])))))
            except (OSError, subprocess.SubprocessError, json.JSONDecodeError, TypeError, ValueError) as error:
                return _refusal(str(error), self.phase)
        return counts[0], counts[1]

    def set_phase_bead(self, bead_id: str, root: str) -> Refusal | None:
        try:
            result = subprocess.run(
                ["bd", "update", bead_id, "--set-metadata", f"phase_bead={root}"],
                cwd=self.repo,
                capture_output=True,
                text=True,
                timeout=TIMEOUT,
                check=False,
            )
            return None if result.returncode == 0 else _refusal(result.stderr.strip(), self.phase)
        except (OSError, subprocess.SubprocessError) as error:
            return _refusal(str(error), self.phase)
