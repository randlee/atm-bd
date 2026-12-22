"""The one readiness calculation: which beads `bd ready` would list, decided from one phase read
(`bd --readonly list -l phase-<x> --all --exclude-label anchor -n 0 --json`). Line citations are to beads
(github.com/steveyegge/beads) at d021f43ba. Outside blockers stay blocked until bd ready confirms them cleared."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any, cast

# A closed or pinned target never blocks (blocked_consistency.go:1745-1756, blocked_state.go:46).
CLEARED = {"closed", "pinned"}
# Hidden from ready work by type: sqlbuild/ready.go:16-24 plus domain/infra_types.go:5.
EXCLUDED_TYPES = {"merge-request", "gate", "molecule", "rig", "agent", "role", "message"}
# How far up a blocker's target is looked for inside the blocked parent's own subtree (blocked_consistency.go:1530).
SUBTREE_DEPTH = 4


# REQ-ABD-0092: the one readiness calculation in atm-bd
def ready_ids(rows: list[dict[str, Any]], now: datetime, cleared=()) -> set[str]:
    by_id = {row["id"]: row for row in rows}
    children: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        if parent := _parent(row):
            children.setdefault(parent, []).append(row)

    def gate_holds(edge: dict[str, Any]) -> bool:
        # waits-for (blocked_state.go:39-131): blocks while the spawner has a child that is not closed or pinned,
        # unless gate is any-children and one child closed; also_blocks also blocks while the spawner itself is open.
        spawner, meta = by_id[edge["depends_on_id"]], _meta(edge)
        kids = children.get(spawner["id"], [])
        waiting = any(k.get("status") not in CLEARED for k in kids) and not (
            meta.get("gate", "all-children") == "any-children" and any(k.get("status") == "closed" for k in kids)
        )
        return waiting or (meta.get("also_blocks") is True and spawner.get("status") not in CLEARED)

    def reasons(row: dict[str, Any]) -> list[str]:
        # A bead's own blocking edges (blocked_consistency.go:1745-1756, legs 1, 2 and 5 of :1456-1503):
        # blocks and conditional-blocks onto a target that is not closed or pinned; a waits-for gate that holds.
        return blockers(row, by_id, cleared) + [
            d["depends_on_id"] for d in edges(row, by_id, "waits-for") if gate_holds(d)
        ]

    def inside(target: str, root: str) -> bool:
        for _ in range(SUBTREE_DEPTH):
            target = _parent(by_id.get(target, {})) or ""
            if target == root:
                return True
        return False

    darkened: dict[str, bool] = {}

    def darkens(bead_id: str) -> bool:
        # A blocked parent blocks its children (legs 3 and 4, blocked_consistency.go:1480-1493) unless every reason
        # it has points inside its own subtree and nothing above it darkens it (gastownhall/beads#6506, :875-925).
        if bead_id not in darkened:
            darkened[bead_id] = False  # a malformed parent cycle stays bright, as bd's greatest explained set does
            row = by_id[bead_id]
            parent = _parent(row)
            darkened[bead_id] = row.get("status") not in CLEARED and (
                any(not inside(t, bead_id) for t in reasons(row)) or (parent in by_id and darkens(cast(str, parent)))
            )
        return darkened[bead_id]

    def deferred(row: dict[str, Any]) -> bool:
        # Ready work hides the direct children of a deferred parent (sqlbuild/ready.go:119-140): status deferred, or
        # a future defer_until. bd applies it to the direct parent only, not the whole chain.
        return row.get("status") == "deferred" or _future(row.get("defer_until"), now)

    ready = set()
    for row in rows:
        parent = _parent(row)
        # REQ-ABD-0092: a child of a blocked parent is never ready
        if parent in by_id and (darkens(cast(str, parent)) or deferred(by_id[parent])):  # (1) ancestors first
            continue
        if reasons(row):  # (2) own blocking edges
            continue
        if (
            row.get("status") == "open"  # (3) eligibility: ready.go:202-205
            and row.get("issue_type") not in EXCLUDED_TYPES  # ready.go:16
            and not row.get("pinned")  # ready.go:247
            and not row.get("ephemeral")  # ready.go:251
            and not _future(row.get("defer_until"), now)  # ready.go:274
        ):
            ready.add(row["id"])
    return ready


def blockers(row: dict[str, Any], by_id: dict[str, Any], cleared=()) -> list[str]:
    """The ids a row's blocks and conditional-blocks edges point at that are not closed or pinned; cron uses it too."""
    targets = (d["depends_on_id"] for d in edges(row, by_id, "blocks", "conditional-blocks", external=True))
    return [
        target
        for target in targets
        if (target not in cleared if target not in by_id else by_id[target].get("status") not in CLEARED)
    ]


def edges(row: dict[str, Any], by_id: dict[str, Any], *kinds: str, external=False) -> list[dict[str, Any]]:
    """A row's own dependency edges of `kinds` onto a bead in `by_id`; queues' blocker line uses it too."""
    return [
        d
        for d in row.get("dependencies") or []
        if isinstance(d, dict)
        and d.get("type") in kinds
        and d.get("issue_id", row["id"]) == row["id"]
        and isinstance(d.get("depends_on_id"), str)
        and (external or d["depends_on_id"] in by_id)
    ]


def _parent(row: dict[str, Any]) -> str | None:
    if isinstance(row.get("parent"), str) and row["parent"]:
        return row["parent"]
    return next(
        (
            d.get("depends_on_id")
            for d in row.get("dependencies") or []
            if isinstance(d, dict)
            and d.get("type") == "parent-child"
            and d.get("issue_id", row.get("id")) == row.get("id")
        ),
        None,
    )


def _meta(edge: dict[str, Any]) -> dict[str, Any]:
    raw = edge.get("metadata") or {}
    if isinstance(raw, str):
        try:
            raw = json.loads(raw or "{}")
        except ValueError:
            return {}
    return raw if isinstance(raw, dict) else {}


def _future(stamp: Any, now: datetime) -> bool:
    """Whether `stamp` is after `now`; a missing, malformed or naive stamp is not in the future (#609)."""
    try:
        return datetime.fromisoformat(stamp) > now
    except (TypeError, ValueError):
        return False
