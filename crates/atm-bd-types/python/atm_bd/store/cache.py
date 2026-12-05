"""BeadStore copied from atm-bd-orchestration 9ab8be4; adapted for lite."""

from __future__ import annotations

import shutil
import uuid
from pathlib import Path

from atm_bd_types import ErrorId, PatchKind, Refusal, Stage, Status
from atm_bd_types._native import stack_of

from atm_bd import bead, encode_evidence, layer, stack
from atm_bd.beads import _stage

from ._cache_binding import cache_module as bd_cache_rs


def _refusal(exc, phase: str, bead: str = ""):
    code = getattr(exc, "code", "")
    kind = {"BD_CACHE.NOT_FOUND": ErrorId.BEAD_NOT_FOUND, "BD_CACHE.PRECONDITION": ErrorId.BEAD_RACED}.get(
        code, ErrorId.CACHE_UNAVAILABLE
    )
    return Refusal(kind, phase=phase, bead=bead, reason=str(exc))


class CacheStore:
    def __init__(self, cache, phase: str):
        self.cache = cache
        self.phase = phase

    @staticmethod
    def for_phase(phase: str) -> CacheStore | Refusal:
        try:
            cwd = Path.cwd()
            root = next((p for p in (cwd, *cwd.parents) if (p / ".beads").is_dir()), None)
            if root is None:
                return Refusal(ErrorId.CACHE_UNAVAILABLE, phase=phase, reason=f"no .beads directory at or above {cwd}")
            binary = shutil.which("bd")
            if binary is None:
                raise FileNotFoundError("bd executable not found on PATH")
            return CacheStore(bd_cache_rs.Cache(str(root), bd_binary=binary, scopes=[phase]), phase)
        except (bd_cache_rs.CacheError, OSError, RuntimeError, ValueError) as exc:
            return _refusal(exc, phase)

    def _view(self, bead_id: str):
        return self.cache.get(bead_id)["row"]

    def _views(self, phase: str):
        return self.cache.list(phase)["rows"]

    @staticmethod
    def _blocks_index(views):
        index: dict[str, list[str]] = {}
        for view in views:
            bead = view["bead"]
            for edge in bead.get("dependencies", []):
                if edge.get("type") == "blocks":
                    index.setdefault(edge.get("depends_on_id"), []).append(bead["id"])
        return index

    def _convert(self, view, blocks_index, inherited=None):
        row = view["bead"]
        metadata = row.get("metadata") or {}
        gate_metadata = inherited if inherited is not None else metadata
        labels = row.get("labels") or []
        status = Status.parse(row["status"])
        if status is None:
            raise ValueError(f"unknown bead status {row['status']!r}")
        stage = _stage(labels)
        open_blockers = view["blocked"]
        if open_blockers is None:
            raise ValueError(
                f"blockers for {row['id']} are unknown; run `atm cron trigger --phase {self.phase}` and retry"
            )
        blocks_ids = blocks_index.get(row["id"], [])
        ledger = None
        if stage == Stage.STACK:
            ledger = stack(
                [layer(x["branch"], x["head"], x["pr"], x.get("base") or None) for x in metadata.get("layers", [])]
            )
        return bead(
            row["id"],
            status,
            stage,
            row.get("assignee") or None,
            open_blockers=open_blockers,
            blocks_ids=blocks_ids,
            branch=row.get("branch") or gate_metadata.get("branch") or None,
            stack_bead=metadata.get("stack_bead") or None,
            sprint=metadata.get("sprint_bead") or None,
            phase=metadata.get("phase_bead") or None,
            checked_bead=metadata.get("checked_bead"),
            stack=ledger,
            title=str(row.get("title") or ""),
            priority=row.get("priority", 0),
            parent_id=next(
                (edge["depends_on_id"] for edge in row.get("dependencies", []) if edge.get("type") == "parent-child"),
                None,
            ),
            base=row.get("base") or gate_metadata.get("base_commit") or gate_metadata.get("base") or None,
        )

    def refresh(self, bead_ids: list[str | None]):
        if any(bead_id is None for bead_id in bead_ids):
            return Refusal(ErrorId.REQUEST_INVALID, phase=self.phase, field="bead scope")
        try:
            self.cache.refresh([bead_id for bead_id in bead_ids if bead_id is not None], 20)
            return None
        except (bd_cache_rs.CacheError, KeyError, TypeError, ValueError, OSError, RuntimeError) as exc:
            return _refusal(exc, self.phase)

    def show(self, bead_id: str | None):
        if bead_id is None:
            return Refusal(ErrorId.STACK_NOT_RECORDED, phase=self.phase, branch="")
        try:
            view = self._view(bead_id)
            if "stage:stack" in (view["bead"].get("labels") or []):
                if (error := self.refresh([bead_id])) is not None:
                    return error
                view = self._view(bead_id)
            views = self._views(self.phase)
            return self._convert(view, self._blocks_index(views))
        except (bd_cache_rs.CacheError, KeyError, TypeError, ValueError, OSError, RuntimeError) as exc:
            return _refusal(exc, self.phase, bead_id)

    def list(self, phase: str):
        try:
            views = self._views(phase)
            blocks_index = self._blocks_index(views)
            # Copy hexide's parent metadata inheritance from the same cached snapshot.
            rows = {view["bead"]["id"]: view["bead"] for view in views}

            def metadata(bead_id):
                chain, seen = [], set()
                while bead_id in rows and bead_id not in seen:
                    seen.add(bead_id)
                    row = rows[bead_id]
                    chain.append(row.get("metadata") or {})
                    bead_id = next(
                        (
                            edge["depends_on_id"]
                            for edge in row.get("dependencies", [])
                            if edge.get("type") == "parent-child"
                        ),
                        None,
                    )
                result = {}
                for values in reversed(chain):
                    result.update(values)
                return result

            return [self._convert(view, blocks_index, metadata(view["bead"]["id"])) for view in views]
        except (bd_cache_rs.CacheError, KeyError, TypeError, ValueError, OSError, RuntimeError) as exc:
            return _refusal(exc, phase)

    def ready(self, phase: str):
        try:
            ready = self.cache.ready(phase)["ready"]
            views = self._views(phase)
            blocks_index = self._blocks_index(views)
            views_by_id = {view["bead"]["id"]: view for view in views}
            return [self._convert(views_by_id[row["bead"]["id"]], blocks_index) for row in ready]
        except (bd_cache_rs.CacheError, KeyError, TypeError, ValueError, OSError, RuntimeError) as exc:
            return _refusal(exc, phase)

    def target_layer(self, checked_bead):
        try:
            if checked_bead.stack_bead is None or checked_bead.branch is None:
                return Refusal(ErrorId.STACK_NOT_RECORDED, branch=checked_bead.branch or "")
            stack = self.show(checked_bead.stack_bead)
            if isinstance(stack, Refusal):
                return stack
            ledger = stack_of(stack)
            layer = next((x for x in ledger.layers if x.branch == checked_bead.branch), None) if ledger else None
            return layer or Refusal(ErrorId.STACK_NOT_RECORDED, branch=checked_bead.branch)
        except (bd_cache_rs.CacheError, KeyError, TypeError, ValueError, OSError, RuntimeError) as exc:
            return _refusal(exc, self.phase, checked_bead.id)

    def update(self, patch, actor: str):
        try:
            if patch.kind == PatchKind.ASSIGN:
                args = {"assignee": patch.agent}
            elif patch.kind == PatchKind.START:
                args = {"status": Status.IN_PROGRESS.as_str()}
            elif patch.kind == PatchKind.REOPEN:
                args = {"status": Status.OPEN.as_str(), "assignee": ""}
            elif patch.kind == PatchKind.CLOSE:
                args = {"reason": encode_evidence(patch.evidence)}
            else:
                raise ValueError(f"unsupported patch kind {patch.kind!r}")
            operation = "close" if patch.kind == PatchKind.CLOSE else "update"
            self.cache.write(
                patch.bead_id,
                operation,
                args,
                {"status": patch.expected_status.as_str(), "assignee": patch.expected_assignee or ""},
                str(uuid.uuid4()),
                actor,
            )
            return None
        except (bd_cache_rs.CacheError, KeyError, TypeError, ValueError, OSError, RuntimeError) as exc:
            return _refusal(exc, self.phase, patch.bead_id)

    def _resolve_obsolete_start(self, item):
        """Settle only a stale start whose bead is already closed in bd."""
        if (
            item.get("op") != "update"
            or item.get("args") != {"status": "in_progress"}
            or (item.get("precondition") or {}).get("status") != "open"
            or not str(item.get("last_error") or "").startswith("BD_CACHE.PRECONDITION:")
        ):
            return False
        try:
            self.cache.refresh([item["bead"]], 4)
            if self.cache.get(item["bead"])["row"]["bead"]["status"] != "closed":
                return False
            self.cache.resolve(item["seq"], "start superseded by closed bead", item["actor"])
            return True
        except (bd_cache_rs.CacheError, KeyError, TypeError, ValueError, OSError, RuntimeError):
            return False

    def drain(self):
        """Drain the journal and return this phase's unannounced escalations."""
        self.cache.drain(20, 25)
        return [
            item
            for item in self.cache.unannounced_escalations()
            if item.get("phase") == self.phase and not self._resolve_obsolete_start(item)
        ]

    def mark_announced(self, seq: int):
        self.cache.mark_announced(seq)
