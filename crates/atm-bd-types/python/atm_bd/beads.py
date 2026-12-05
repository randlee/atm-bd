"""Cache-backed bead snapshots for the lite cron."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Iterable
from dataclasses import dataclass
from importlib import import_module
from pathlib import Path
from typing import Any, Protocol

from atm_bd_types import Bead, ErrorId, Refusal, Stage, Status

from . import COMMAND_TIMEOUT_SECONDS
from .command import CommandRunner
from .command import run as run_command


def unavailable(reason: str, phase: str) -> Refusal:
    return Refusal(ErrorId.CACHE_UNAVAILABLE, phase=phase, reason=reason or "read failed")


def _not_found(message: str) -> bool:
    message = message.lower()
    return "no issue found matching" in message or "no issues found" in message


def _stage(labels: Iterable[object]) -> Stage:
    for label in labels:
        if isinstance(label, str) and label.startswith("stage:"):
            return Stage.parse(label.removeprefix("stage:"))
    return Stage.OTHER


class BeadReader(Protocol):
    def show(self, bead_id: str) -> Bead | Refusal: ...
    def open_phase_beads(self, root: str) -> list[str] | Refusal: ...
    def inbox_counts(self, caller: str) -> tuple[int, int] | Refusal: ...


class BdCli:
    """Read a bead or inbox using bounded live CLI calls."""

    def __init__(self, repo: Path, phase: str, runner: CommandRunner | None = None) -> None:
        self.repo = repo
        self.phase = phase
        self.runner = runner or subprocess.run

    def _run(self, args: list[str]) -> subprocess.CompletedProcess[str] | Refusal:
        return run_command(
            args,
            cwd=self.repo,
            phase=self.phase,
            error_id=ErrorId.CACHE_UNAVAILABLE,
            timeout=COMMAND_TIMEOUT_SECONDS,
            runner=self.runner,
        )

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
            stage = _stage(row.get("labels", []))
            return Bead(
                id=str(row["id"]),
                status=status,
                stage=stage,
                assignee=row.get("assignee"),
                open_blockers=[],
                blocks_ids=[],
                branch=metadata.get("branch"),
                stack_bead=metadata.get("stack_bead"),
                sprint=metadata.get("sprint_bead"),
                phase=metadata.get("phase_bead"),
                checked_bead=metadata.get("checked_bead"),
                stack=None,
            )
        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
            return unavailable(str(error), self.phase)

    def open_phase_beads(self, root: str) -> list[str] | Refusal:
        """Read nonclosed beads whose phase metadata names the given root."""
        result = self._run(["bd", "list", "--all", "--limit", "0", "--metadata-field", f"phase_bead={root}", "--json"])
        if isinstance(result, Refusal):
            return result
        if result.returncode:
            return unavailable(result.stderr.strip(), self.phase)
        try:
            rows = json.loads(result.stdout)
            if not isinstance(rows, list):
                raise TypeError("bd list did not return an array")
            open_ids = []
            for row in rows:
                if not isinstance(row, dict) or not isinstance(row.get("id"), str):
                    raise TypeError("bd list returned a bead without an id")
                metadata = row.get("metadata") or {}
                if not isinstance(metadata, dict):
                    raise TypeError("bd list returned invalid metadata")
                if metadata.get("phase_bead") != root:
                    continue
                status = Status.parse(str(row.get("status", "")))
                if status is None:
                    raise ValueError(f"bd list returned unknown status {row.get('status')!r}")
                if status != Status.CLOSED:
                    open_ids.append(row["id"])
            return sorted(set(open_ids))
        except (json.JSONDecodeError, TypeError, ValueError) as error:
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


@dataclass(frozen=True)
class CachedBead:
    id: str
    title: str
    status: Status
    priority: int
    stage: Stage
    assignee: str | None
    branch: str | None
    parent_id: str | None
    checked_bead: str | None
    open_blockers: tuple[str, ...]
    base: str | None = None


class Cache:
    """Read a phase's bead graph and journal guarded parent closes."""

    def __init__(self, phase: str, cache: Any) -> None:
        self.phase = phase
        self.cache = cache

    @classmethod
    def for_phase(cls, phase: str) -> Cache | Refusal:
        cwd = Path.cwd().resolve()
        root = next((path for path in (cwd, *cwd.parents) if (path / ".beads").is_dir()), None)
        if root is None:
            return Refusal(ErrorId.CACHE_UNAVAILABLE, phase=phase, reason=f"no .beads directory at or above {cwd}")
        try:
            native = import_module("bd_cache_rs")
            return cls(phase, native.Cache(str(root), scopes=[phase]))
        except Exception as error:  # noqa: BLE001 - translate native cache exceptions.
            return cls._refusal(phase, error)

    @staticmethod
    def _refusal(phase: str, error: Exception, bead: str | None = None) -> Refusal:
        code = getattr(error, "code", "")
        error_id = ErrorId.BEAD_RACED if code == "BD_CACHE.PRECONDITION" else ErrorId.CACHE_UNAVAILABLE
        context = {"phase": phase, "reason": str(error)}
        if bead is not None:
            context["bead"] = bead
        return Refusal(error_id, **context)

    def list(self) -> list[CachedBead] | Refusal:
        """Read all cached beads, refusing a view with no ready-base blocked set."""
        result = self._list(allow_missing_base=False)
        if result is None:
            return self._refusal(self.phase, RuntimeError("missing ready base"))
        return result

    def list_for_sync(self) -> list[CachedBead] | Refusal | None:
        """Read rows for freshness checks; ``None`` marks a cut ready-base view."""
        return self._list(allow_missing_base=True)

    def _list(self, *, allow_missing_base: bool) -> list[CachedBead] | Refusal | None:
        try:
            reply = self.cache.list(self.phase)
            rows = reply["rows"]
            if not isinstance(rows, list):
                raise TypeError("cache list rows must be a list")
            beads: dict[str, CachedBead] = {}
            missing_ready_base = False
            for view in rows:
                if not isinstance(view, dict):
                    raise TypeError("cache list contains a non-object bead view")
                row = view["bead"]
                if not isinstance(row, dict):
                    raise TypeError("cache list contains an invalid bead view")
                bead_id = row["id"]
                if not isinstance(bead_id, str) or not bead_id:
                    raise TypeError("cached bead id must be a non-empty string")
                status = Status.parse(str(row["status"]))
                if status is None:
                    raise ValueError(f"unknown cached status {row['status']!r}")
                priority = row.get("priority")
                if not isinstance(priority, int) or isinstance(priority, bool):
                    raise TypeError(f"cached priority for {bead_id} must be an integer")
                if "blocked" not in view:
                    raise TypeError("cache list contains a bead view without blocked data")
                blocked = view["blocked"]
                labels = row.get("labels") or []
                if not isinstance(labels, list):
                    raise TypeError(f"cached labels for {bead_id} must be a list")
                stage = _stage(labels)
                parent_ids = [
                    edge["depends_on_id"] for edge in row.get("dependencies", []) if edge.get("type") == "parent-child"
                ]
                if len(parent_ids) > 1:
                    raise ValueError(f"cached bead {bead_id} has multiple parents")
                parent = parent_ids[0] if parent_ids else None
                metadata = row.get("metadata") or {}
                if not isinstance(metadata, dict):
                    raise TypeError(f"cached metadata for {bead_id} must be an object")
                if blocked is None:
                    if allow_missing_base:
                        missing_ready_base = True
                        continue
                    raise TypeError("cache list contains blocked=None because the ready base is unavailable")
                if not isinstance(blocked, list):
                    raise TypeError("cache list contains an invalid bead view")
                if any(not isinstance(blocker, str) or not blocker for blocker in blocked):
                    raise TypeError(f"cached blockers for {bead_id} must be non-empty strings")
                bead = CachedBead(
                    bead_id,
                    str(row.get("title") or ""),
                    status,
                    priority,
                    stage,
                    row.get("assignee") or None,
                    metadata.get("branch"),
                    parent,
                    metadata.get("checked_bead"),
                    tuple(blocked),
                    row.get("base") or metadata.get("base"),
                )
                if bead_id in beads:
                    raise ValueError(f"duplicate cached bead {bead_id}")
                beads[bead_id] = bead
            if missing_ready_base:
                return None
            return list(beads.values())
        except Exception as error:  # noqa: BLE001 - malformed cache replies are refused.
            return self._refusal(self.phase, error)

    def close(self, bead: CachedBead, *, reason: str = "all child beads are closed") -> Refusal | None:
        try:
            self.cache.write(
                bead.id,
                "close",
                {"reason": reason},
                {"status": bead.status.as_str(), "assignee": bead.assignee or ""},
                f"atm-bd-lite-cron:{self.phase}:{bead.id}",
                "atm-bd-lite-cron",
            )
            return None
        except Exception as error:  # noqa: BLE001 - translate native cache exceptions.
            return self._refusal(self.phase, error, bead.id)

    def close_handle(self) -> None:
        self.cache.close()
