"""ready.ready_ids over fixed phase rows and a fixed clock: one fixture per rule."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from atm_bd.ready import ready_ids

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)
LATER, EARLIER = "2026-12-21T00:00:00Z", "2026-12-19T00:00:00Z"


def bead(bead_id, status="open", parent=None, deps=(), **extra):
    return {
        "id": bead_id,
        "status": status,
        "issue_type": "task",
        "parent": parent,
        "dependencies": [{"issue_id": bead_id, "depends_on_id": t, "type": k, "metadata": m} for k, t, m in deps],
        **extra,
    }


def blocks(target, kind="blocks"):
    return (kind, target, "{}")


def test_open_unblocked_bead_is_ready():
    assert ready_ids([bead("a")], NOW) == {"a"}


def test_blocks_on_open_target_and_cleared_target():
    rows = [bead("x"), bead("p", status="pinned"), bead("a", deps=[blocks("x")]), bead("b", deps=[blocks("p")])]
    assert ready_ids(rows, NOW) == {"x", "b"}


def test_conditional_blocks_blocks_like_blocks():
    rows = [bead("x", status="in_progress"), bead("a", deps=[blocks("x", "conditional-blocks")])]
    assert ready_ids(rows, NOW) == set()


@pytest.mark.records("REQ-ABD-0092")
def test_outside_blocker_blocks_unless_cleared():
    rows = [bead("a", deps=[blocks("other-phase-bead")])]
    assert ready_ids(rows, NOW) == set()
    assert ready_ids(rows, NOW, ["other-phase-bead"]) == {"a"}


@pytest.mark.records("REQ-ABD-0092")
def test_child_of_blocked_parent_is_not_ready():
    rows = [bead("x"), bead("p", status="in_progress", deps=[blocks("x")]), bead("c", parent="p")]
    assert ready_ids(rows, NOW) == {"x"}


@pytest.mark.records("REQ-ABD-0092")
def test_grandchild_of_blocked_grandparent_is_not_ready():
    rows = [
        bead("x"),
        bead("g", status="in_progress", deps=[blocks("x")]),
        bead("p", status="in_progress", parent="g"),
        bead("c", parent="p"),
    ]
    assert ready_ids(rows, NOW) == {"x"}


def test_parent_blocked_only_by_its_own_subtree_keeps_children_ready():
    # gastownhall/beads#6506: a close gate on its own child does not darken the children.
    rows = [bead("p", status="in_progress", deps=[blocks("c")]), bead("c", parent="p")]
    assert ready_ids(rows, NOW) == {"c"}


def test_closed_blocked_parent_does_not_darken():
    rows = [bead("x"), bead("p", status="closed", deps=[blocks("x")]), bead("c", parent="p")]
    assert ready_ids(rows, NOW) == {"x", "c"}


def test_deferred_parent_hides_direct_children_only():
    rows = [
        bead("p", status="deferred"),
        bead("c", status="in_progress", parent="p"),
        bead("g", parent="c"),
        bead("q", status="in_progress", defer_until=LATER),
        bead("d", parent="q"),
        bead("r", status="in_progress", defer_until=EARLIER),
        bead("e", parent="r"),
    ]
    assert ready_ids(rows, NOW) == {"g", "e"}


def test_waits_for_all_children():
    rows = [
        bead("s", status="in_progress"),
        bead("k1", status="closed", parent="s"),
        bead("k2", parent="s"),
        bead("w", deps=[("waits-for", "s", '{"gate": "all-children"}')]),
    ]
    assert "w" not in ready_ids(rows, NOW)
    rows[2]["status"] = "closed"
    assert "w" in ready_ids(rows, NOW)


def test_waits_for_any_children_opens_on_first_closed_child():
    rows = [
        bead("s", status="in_progress"),
        bead("k1", status="closed", parent="s"),
        bead("k2", parent="s"),
        bead("w", deps=[("waits-for", "s", '{"gate": "any-children"}')]),
    ]
    assert "w" in ready_ids(rows, NOW)


def test_waits_for_also_blocks_holds_while_spawner_open():
    rows = [bead("s", status="in_progress"), bead("w", deps=[("waits-for", "s", '{"also_blocks": true}')])]
    assert ready_ids(rows, NOW) == set()
    rows[0]["status"] = "closed"
    assert ready_ids(rows, NOW) == {"w"}


def test_eligibility():
    rows = [
        bead("ip", status="in_progress"),
        bead("gate", issue_type="gate"),
        bead("mol", issue_type="molecule"),
        bead("mr", issue_type="merge-request"),
        bead("rig", issue_type="rig"),
        bead("pin", pinned=True),
        bead("eph", ephemeral=True),
        bead("later", defer_until=LATER),
        bead("past", defer_until=EARLIER),
    ]
    assert ready_ids(rows, NOW) == {"past"}


@pytest.mark.records("REQ-ABD-0092")
def test_cleared_does_not_override_open_in_phase_blocker():
    rows = [bead("outside"), bead("a", deps=[blocks("outside")])]
    assert "a" not in ready_ids(rows, NOW, ["outside"])


@pytest.mark.records("REQ-ABD-0092")
def test_readiness_consumers_do_not_inspect_dependency_fields():
    import ast
    import re
    from pathlib import Path

    root = Path(__file__).resolve().parents[2] / "python"
    failures = []
    for path in root.rglob("*.py"):
        if path == root / "atm_bd" / "ready.py":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        consumers = any(
            isinstance(node, ast.ImportFrom) and node.module in ("ready", "atm_bd.ready") for node in tree.body
        )
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if not consumers and not re.search(r"ready|blocker|dispatchable", node.name):
                continue
            literals = {
                part.value for part in ast.walk(node) if isinstance(part, ast.Constant) and isinstance(part.value, str)
            }
            if literals & {"depends_on_id", "blocks", "conditional-blocks", "waits-for"}:
                failures.append(f"{path.relative_to(root)}:{node.lineno}:{node.name}")
    assert failures == []
