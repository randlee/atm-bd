"""Deterministic tests for cache-driven lite cron planning and writes."""

from __future__ import annotations

import importlib.util
import shlex
import sys
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest
from atm_bd import cron as cron_impl
from atm_bd.beads import Cache, CachedBead
from atm_bd.git import DispatchGateFacts
from atm_bd_types import (
    Assign,
    AssignVars,
    CheckState,
    ErrorId,
    Params,
    Refusal,
    Report,
    Stage,
    Status,
    TaskFact,
    TaskState,
)

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "atm-bd-cron-impl.py"
SPEC = importlib.util.spec_from_file_location("lite_cron", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
cron = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = cron
sys.path.insert(0, str(SCRIPT.parent))
try:
    SPEC.loader.exec_module(cron)
finally:
    sys.path.remove(str(SCRIPT.parent))
assert cron.plan is cron_impl.plan
assert cron.assign_pass is cron_impl.assign_pass
assert cron.close_pass is cron_impl.close_pass
ACTUAL_DISPATCH_GATE_FACTS = cron.shared_git.dispatch_gate_facts


@pytest.fixture(autouse=True)
def mock_tick_external_reads(monkeypatch):
    monkeypatch.setattr(cron, "_assignment_store", lambda cache, phase: cache)
    monkeypatch.setattr(cron, "prepare_assignment", lambda *_args: True)
    monkeypatch.setattr(
        cron.shared_atm,
        "read_team_roles",
        lambda *_args: {"ab-quality": "qa", "qa-something": "dev"},
    )
    monkeypatch.setattr(
        cron.shared_git, "dispatch_gate_fetch", lambda *_args, **_kwargs: None
    )
    monkeypatch.setattr(
        cron.shared_git, "dispatch_gate_worktrees", lambda *_args, **_kwargs: ()
    )
    monkeypatch.setattr(
        cron.shared_git,
        "dispatch_gate_facts",
        lambda *_args, **_kwargs: DispatchGateFacts(True, True, (), True),
    )


def bead(
    bead_id: str,
    *,
    title: str = "",
    status: Status = Status.OPEN,
    priority: int = 2,
    stage: Stage = Stage.OTHER,
    assignee: str | None = None,
    branch: str | None = None,
    parent: str | None = None,
    checked_bead: str | None = None,
    blockers: tuple[str, ...] = (),
    base: str | None = None,
) -> CachedBead:
    return CachedBead(
        bead_id,
        title,
        status,
        priority,
        stage,
        assignee,
        branch,
        parent,
        checked_bead,
        blockers,
        base,
    )


def test_plan_closes_parent_chain_bottom_up_and_never_closes_leaf() -> None:
    rows = [
        bead("root"),
        bead("parent", parent="root"),
        bead("child", status=Status.CLOSED, parent="parent"),
        bead("leaf", status=Status.OPEN),
    ]

    planned = cron.plan(rows)

    assert planned.close_ids == ("parent", "root")
    assert "leaf" not in planned.close_ids


def test_open_child_keeps_its_parent_and_ancestors_open() -> None:
    rows = [bead("root"), bead("parent", parent="root"), bead("leaf", parent="parent")]

    assert cron.plan(rows).close_ids == ()


class FakeCache:
    def __init__(self, rows: list[CachedBead], fail: set[str] | None = None) -> None:
        self.rows = rows
        self.fail = fail or set()
        self.closed: list[str] = []
        self.did_close = False
        self.list_calls = 0

    def list(self) -> list[CachedBead]:
        self.list_calls += 1
        return self.rows

    def close(
        self, item: CachedBead, *, reason: str = "all child beads are closed"
    ) -> Refusal | None:
        self.closed.append(item.id)
        if item.id in self.fail:
            return Refusal(ErrorId.BEAD_RACED, bead=item.id, reason="changed")
        return None

    def close_handle(self) -> None:
        self.did_close = True


def test_failed_parent_close_skips_ancestors_and_dependent_assignments() -> None:
    rows = [
        bead("root"),
        bead("parent", parent="root"),
        bead("child", status=Status.CLOSED, parent="parent"),
        bead("released", stage=Stage.DEV, assignee="dev", blockers=("parent",)),
    ]
    cache = FakeCache(rows, {"parent"})
    facts = SimpleNamespace(
        phase="bo",
        tasks=[],
        phase_file=SimpleNamespace(profile="lite", phase_lead="lead"),
    )
    params = Params([("dev_template", "dev.xml")])

    actions = cron.decide(facts, params, lambda _phase: cache)

    assert cache.closed == ["parent"]
    assert cache.did_close
    assert not any(isinstance(action, Assign) for action in actions)
    assert any(
        action.bead_id == "parent" for action in actions if hasattr(action, "bead_id")
    )


def test_successful_close_assigns_released_and_already_ready_beads() -> None:
    rows = [
        bead("parent"),
        bead("child", status=Status.CLOSED, parent="parent"),
        bead("released", stage=Stage.FIX, assignee="dev", blockers=("parent",)),
        bead("already-ready", stage=Stage.DEV, assignee="dev"),
        bead("unrelated", stage=Stage.DEV),
    ]
    cache = FakeCache(rows)
    facts = SimpleNamespace(
        phase="bo",
        tasks=[],
        phase_file=SimpleNamespace(profile="lite", phase_lead="lead"),
    )
    params = Params([("dev_template", "dev.xml")])

    actions = cron.decide(facts, params, lambda _phase: cache)

    assert cache.closed == ["parent"]
    assigned = [action for action in actions if isinstance(action, Assign)]
    assert [action.bead_id for action in assigned] == ["already-ready", "released"]
    assert all(action.to == "dev" for action in assigned)


def test_unknown_task_facts_allow_closes_but_suppress_assignments() -> None:
    rows = [
        bead("parent"),
        bead("child", status=Status.CLOSED, parent="parent"),
        bead("released", stage=Stage.DEV, assignee="dev", blockers=("parent",)),
    ]
    cache = FakeCache(rows)
    facts = SimpleNamespace(
        phase="bo",
        tasks=None,
        phase_file=SimpleNamespace(profile="lite", phase_lead="lead"),
    )

    actions = cron.decide(
        facts,
        Params([("dev_template", "dev.xml")]),
        lambda _: cache,
    )

    assert cache.closed == ["parent"]
    assert not any(isinstance(action, Assign) for action in actions)


def test_reopened_ready_bead_with_only_complete_task_is_assigned() -> None:
    cache = FakeCache([bead("reopened", stage=Stage.DEV, assignee="dev")])
    facts = SimpleNamespace(
        phase="bo",
        tasks=[TaskFact("old-task", "dev", TaskState.COMPLETE, "reopened")],
        phase_file=SimpleNamespace(profile="lite", phase_lead="lead"),
    )

    actions = cron.decide(
        facts,
        Params([("dev_template", "dev.xml")]),
        lambda _: cache,
    )

    assert [
        (action.to, action.bead_id) for action in actions if isinstance(action, Assign)
    ] == [("dev", "reopened")]


def test_ready_staged_bead_without_assignee_reports_params_error() -> None:
    cache = FakeCache([bead("unassigned", stage=Stage.DEV)])
    facts = SimpleNamespace(
        phase="bo",
        tasks=[],
        phase_file=SimpleNamespace(profile="lite", phase_lead="lead"),
    )

    actions = cron.decide(
        facts,
        Params([("dev_template", "dev.xml")]),
        lambda _: cache,
    )

    assert actions == [
        Report(
            "cron:params:unassigned",
            "config",
            "unassigned",
            "bead has no assignee",
        )
    ]


def test_assignment_cap_counts_active_and_assigned_tasks() -> None:
    rows = [
        bead("dev-low", stage=Stage.DEV, assignee="dev", priority=3),
        bead("dev-high", stage=Stage.DEV, assignee="dev", priority=1),
        bead("dev-middle", stage=Stage.DEV, assignee="dev", priority=2),
        bead("one-low", stage=Stage.FIX, assignee="one", priority=3),
        bead("one-high", stage=Stage.FIX, assignee="one", priority=1),
        bead("full", stage=Stage.DEV, assignee="full", priority=0),
        bead("qa-low", stage=Stage.DEV, assignee="ab-quality", priority=0),
        bead("qa-mid", stage=Stage.DEV, assignee="ab-quality", priority=1),
        bead("qa-high", stage=Stage.DEV, assignee="ab-quality", priority=2),
        bead("qa-name-low", stage=Stage.DEV, assignee="qa-something", priority=0),
        bead("qa-name-mid", stage=Stage.DEV, assignee="qa-something", priority=1),
        bead("qa-name-high", stage=Stage.DEV, assignee="qa-something", priority=2),
        bead("already", stage=Stage.DEV, assignee="dev", priority=0),
        bead(
            "blocked",
            stage=Stage.DEV,
            assignee="dev",
            priority=0,
            blockers=("still-open",),
        ),
        bead("still-open", stage=Stage.OTHER),
    ]
    cache = FakeCache(rows)
    facts = SimpleNamespace(
        phase="bo",
        tasks=[
            TaskFact("one-task", "one", TaskState.ASSIGNED, None),
            TaskFact("one-active", "one", TaskState.ACTIVE, None),
            TaskFact("dev-active", "dev", TaskState.ACTIVE, None),
            TaskFact("full-a", "full", TaskState.ASSIGNED, None),
            TaskFact("full-b", "full", TaskState.ASSIGNED, None),
            TaskFact("qa-a", "ab-quality", TaskState.ASSIGNED, None),
            TaskFact("qa-b", "ab-quality", TaskState.ACTIVE, None),
            TaskFact("qa-name-a", "qa-something", TaskState.ASSIGNED, None),
            TaskFact("qa-name-b", "qa-something", TaskState.ACTIVE, None),
        ],
        phase_file=SimpleNamespace(profile="lite", phase_lead="lead"),
    )

    actions = cron.decide(facts, Params([("dev_template", "dev.xml")]), lambda _: cache)
    assigned = [action for action in actions if isinstance(action, Assign)]

    assert [(action.to, action.bead_id) for action in assigned] == [
        ("ab-quality", "qa-low"),
        ("ab-quality", "qa-mid"),
        ("ab-quality", "qa-high"),
        ("dev", "already"),
    ]


def test_shared_assign_pass_uses_builder_reports_skips_and_reads_once(
    monkeypatch,
) -> None:
    rows = [
        bead("report", assignee="agent", priority=0),
        bead("skip", assignee="agent", priority=1),
        bead("first", assignee="agent", priority=2),
        bead("second", assignee="agent", priority=3),
        bead("third", assignee="agent", priority=4),
        bead("recognized-unassigned"),
        bead("declined-unassigned"),
    ]
    cache = FakeCache(rows)
    monkeypatch.setenv("PATH", "")

    def build_assign(item, _context):
        if item.id == "report":
            return Report(
                "profile:report", "config", item.id, "profile declined with report"
            )
        if item.id in {"skip", "declined-unassigned"}:
            return None
        if item.id == "recognized-unassigned":
            return Report("profile:marker", "config", item.id, "recognized")
        return Assign(
            f"assign:{item.id}",
            item.assignee,
            item.id,
            "t-test",
            AssignVars(item.id, "bo", "test"),
        )

    actions = cron.assign_pass(cache, [], build_assign)

    assert [action.key for action in actions if isinstance(action, Report)] == [
        "cron:params:recognized-unassigned",
        "profile:report",
    ]
    assert [action.bead_id for action in actions if isinstance(action, Assign)] == [
        "first",
        "second",
    ]
    assert cache.list_calls == 1


def test_assign_builder_receives_open_tasks_and_assignments_so_far() -> None:
    cache = FakeCache(
        [bead("first", assignee="dev"), bead("second", assignee="dev", priority=3)]
    )
    seen = []

    def build(item, context):
        seen.append((item.id, context))
        target = "dev" if item.id == "first" else "other-agent"
        return Assign(
            f"assign:{item.id}",
            target,
            item.id,
            "t-test",
            AssignVars(item.id, "bo", "test"),
        )

    actions = cron.assign_pass(
        cache,
        [
            TaskFact("existing", "qa", TaskState.ACTIVE, "already-open"),
            TaskFact("finished", "qa", TaskState.COMPLETE, "finished-bead"),
        ],
        build,
        agent_roles={"dev": "dev"},
    )

    assert [item for item, _ in seen] == ["first", "second"]
    assert seen[0][1].open_tasks == (
        TaskFact("existing", "qa", TaskState.ACTIVE, "already-open"),
    )
    assert seen[0][1].assigned_beads == ()
    assert seen[1][1].assigned_beads == (cache.rows[0],)
    assert [action.key for action in actions] == [
        "assign:first",
        "cron:assign-mismatch:second",
    ]
    assert isinstance(actions[1], Report)


def test_gated_test_profile_holds_unpublished_dev_bead_and_reports_per_bead(
    monkeypatch,
) -> None:
    # Exercise the shared gate as a test profile; Lite's production gated set is pending abd-hat.
    monkeypatch.setattr(cron, "GATED_KINDS", frozenset({"dev"}))
    rows = [
        bead("sprint-3", title="Sprint 3"),
        bead(
            "dev-a",
            stage=Stage.DEV,
            assignee="dev",
            branch="feature/a",
            base="develop",
            parent="sprint-3",
        ),
        bead(
            "dev-b",
            stage=Stage.DEV,
            assignee="dev",
            branch="feature/b",
            base="develop",
            parent="sprint-3",
        ),
    ]
    cache = FakeCache(rows)
    fetched = []
    checked = []

    def phase_key(name):
        return {"repo": "/repo", "integration_branch": "main"}.get(name)

    monkeypatch.setattr(
        cron.shared_git,
        "dispatch_gate_fetch",
        lambda *_args, **_kwargs: fetched.append(True),
    )
    monkeypatch.setattr(
        cron.shared_git, "dispatch_gate_worktrees", lambda *_args, **_kwargs: ()
    )

    def gate_facts(repo, branch, target, base, worktrees, **_kwargs):
        checked.append((repo, branch, target, base, worktrees))
        return DispatchGateFacts(False, True, (), True)

    monkeypatch.setattr(cron.shared_git, "dispatch_gate_facts", gate_facts)
    facts = SimpleNamespace(
        phase="g",
        now=123,
        tasks=[],
        stack=None,
        phase_file=SimpleNamespace(profile="lite", key=phase_key, phase_lead="lead"),
    )

    actions = cron.decide(facts, Params([("dev_template", "dev.xml")]), lambda _: cache)
    reports = [action for action in actions if isinstance(action, Report)]

    assert fetched == [True]
    assert checked == [
        (Path("/repo").resolve(), "feature/a", "main", "develop", ()),
        (Path("/repo").resolve(), "feature/b", "main", "develop", ()),
    ]
    assert [report.key for report in reports] == [
        "dispatch-gate:dev-a:123",
        "dispatch-gate:dev-b:123",
    ]
    assert [report.bead_id for report in reports] == ["dev-a", "dev-b"]
    assert all(
        report.text.startswith("g: Problem: wave-3 blocked due to branch not on origin")
        for report in reports
    )
    assert "Agents and tasks: dev / dev-a." in reports[0].text
    assert "Agents and tasks: dev / dev-b." in reports[1].text
    assert all("Fix: Push branch feature/" in report.text for report in reports)


def test_lite_has_no_gated_kinds_pending_abd_hat() -> None:
    assert cron.GATED_KINDS == frozenset()


@pytest.mark.parametrize(
    ("assignee", "tasks"),
    [
        (
            "dev",
            [
                TaskFact("one", "dev", TaskState.ACTIVE, None),
                TaskFact("two", "dev", TaskState.ASSIGNED, None),
            ],
        ),
        (None, []),
    ],
)
def test_missing_branch_gate_reports_even_at_cap_or_without_assignee(
    assignee: str | None, tasks: list[TaskFact], monkeypatch
) -> None:
    # This test profile opts into dev gating; Lite itself is ungated pending abd-hat.
    monkeypatch.setattr(cron, "GATED_KINDS", frozenset({"dev"}))

    def fail_if_gate_io(*_args, **_kwargs):
        pytest.fail("a missing branch must be held without external Git reads")

    monkeypatch.setattr(cron.shared_git, "dispatch_gate_fetch", fail_if_gate_io)
    monkeypatch.setattr(cron.shared_git, "dispatch_gate_worktrees", fail_if_gate_io)
    monkeypatch.setattr(
        cron.shared_git, "dispatch_gate_facts", ACTUAL_DISPATCH_GATE_FACTS
    )
    cache = FakeCache(
        [
            bead("sprint-4", title="Sprint 4"),
            bead("dev-held", stage=Stage.DEV, assignee=assignee, parent="sprint-4"),
        ]
    )
    facts = SimpleNamespace(
        phase="g",
        now=456,
        tasks=tasks,
        phase_file=SimpleNamespace(
            profile="lite",
            key=lambda name: {"integration_branch": "main"}.get(name),
            phase_lead="lead",
        ),
    )

    actions = cron.decide(facts, Params([("dev_template", "dev.xml")]), lambda _: cache)

    [report] = [action for action in actions if isinstance(action, Report)]
    assert report.key == "dispatch-gate:dev-held:456"
    assert report.bead_id == "dev-held"
    assert "wave-4 blocked due to branch not on origin" in report.text
    assert "Fix: Push branch <branch> to origin." in report.text
    assert f"Agents and tasks: {assignee or '<unassigned>'} / dev-held." in report.text


def test_lite_roster_team_comes_from_phase_file_not_environment(monkeypatch) -> None:
    seen = []
    monkeypatch.setenv("ATM_TEAM", "wrong-team")
    monkeypatch.setattr(
        cron.shared_atm,
        "read_team_roles",
        lambda team, *_args: seen.append(team) or {"dev": "dev"},
    )
    cache = FakeCache([])
    facts = SimpleNamespace(
        phase="g",
        tasks=[],
        phase_file=SimpleNamespace(
            profile="lite", key=lambda name: {"team": "phase-team"}.get(name)
        ),
    )

    cron.decide(facts, Params([]), lambda _: cache)

    assert seen == ["phase-team"]


def test_unreadable_roster_reports_atm_unavailable_and_assigns_nothing(
    monkeypatch,
) -> None:
    cache = FakeCache([bead("ready", stage=Stage.DEV, assignee="ab-quality")])
    monkeypatch.setattr(
        cron.shared_atm,
        "read_team_roles",
        lambda *_args: Refusal(ErrorId.ATM_UNAVAILABLE, reason="roster timed out"),
    )
    facts = SimpleNamespace(
        phase="g",
        tasks=[],
        phase_file=SimpleNamespace(profile="lite", phase_lead="lead"),
    )

    actions = cron.decide(facts, Params([("dev_template", "dev.xml")]), lambda _: cache)

    assert len(actions) == 1
    assert isinstance(actions[0], Report)
    assert actions[0].key == "cron:roster"
    assert actions[0].text == "g: ATM_UNAVAILABLE: reason=roster timed out"


def test_dispatch_gate_fetch_failure_reports_git_unavailable(monkeypatch) -> None:
    monkeypatch.setattr(cron, "GATED_KINDS", frozenset({"dev"}))
    cache = FakeCache(
        [
            bead(
                "ready",
                stage=Stage.DEV,
                assignee="dev",
                branch="feature",
                base="develop",
            )
        ]
    )
    monkeypatch.setattr(
        cron.shared_git,
        "dispatch_gate_fetch",
        lambda *_args, **_kwargs: Refusal(
            ErrorId.GIT_UNAVAILABLE, phase="g", reason="timed out"
        ),
    )
    facts = SimpleNamespace(
        phase="g",
        now=123,
        tasks=[],
        stack=None,
        phase_file=SimpleNamespace(
            profile="lite",
            key=lambda key: {"repo": "/repo", "integration_branch": "main"}.get(key),
            phase_lead="lead",
        ),
    )

    actions = cron.decide(facts, Params([("dev_template", "dev.xml")]), lambda _: cache)

    [report] = [action for action in actions if isinstance(action, Report)]
    assert report.key == "dispatch-gate:ready:123"
    assert report.text == "g: GIT_UNAVAILABLE: phase=g, reason=timed out"


def test_shared_close_and_assign_pass_use_one_snapshot_and_only_successful_closes() -> (
    None
):
    rows = [
        bead("root"),
        bead("blocker", parent="root"),
        bead("closed-child", status=Status.CLOSED, parent="blocker"),
        bead("released", assignee="dev", blockers=("blocker",)),
    ]
    cache = FakeCache(rows, {"blocker"})
    snapshot = cache.list()
    close_actions, closed = cron.close_pass(cache, snapshot)
    actions = cron.assign_pass(
        cache,
        [],
        lambda item, _context: (
            None
            if item.assignee is None
            else Assign(
                f"assign:{item.id}",
                item.assignee,
                item.id,
                "t-test",
                AssignVars(item.id, "bo", "test"),
            )
        ),
        beads=snapshot,
        closed_ids=closed,
    )

    assert [action.key for action in close_actions if isinstance(action, Report)] == [
        "cron:close:blocker"
    ]
    assert closed == set()
    assert not any(isinstance(action, Assign) for action in actions)
    assert cache.list_calls == 1


@pytest.mark.parametrize(
    ("state", "head", "expected"),
    [
        (CheckState.PASSING, "a" * 40, "assign"),
        (CheckState.FAILING, "a" * 40, "report"),
        (CheckState.PENDING, "a" * 40, "none"),
        (CheckState.NONE, "a" * 40, "none"),
        (CheckState.PASSING, "b" * 40, "none"),
    ],
)
def test_land_assignment_requires_passing_checks_for_exact_top_head(
    state: CheckState, head: str, expected: str
) -> None:
    rows = [bead("land", stage=Stage.LAND, assignee="lead")]
    cache = FakeCache(rows)
    facts = SimpleNamespace(
        phase="bo",
        tasks=[],
        phase_file=SimpleNamespace(
            profile="lite",
            phase_lead="lead",
            key=lambda name: "owner/repo" if name == "repo" else None,
        ),
        stack=SimpleNamespace(
            stack=SimpleNamespace(
                layers=[SimpleNamespace(branch="top", pr=53, head="a" * 40)]
            )
        ),
        top_checks=SimpleNamespace(head=head, state=state),
    )

    actions = cron.decide(
        facts, Params([("land_template", "land.xml")]), lambda _: cache
    )

    if expected == "assign":
        [assignment] = [action for action in actions if isinstance(action, Assign)]
        assert assignment.to == "lead" and assignment.vars.review.commit == "a" * 40
    elif expected == "report":
        [report] = [action for action in actions if isinstance(action, Report)]
        assert report.key == "lite-cron:ci:land"
    else:
        assert actions == []


def test_500_bead_cache_pass_reads_once_and_journals_only_parents() -> None:
    rows = [
        bead(
            f"b{i:03}",
            status=Status.OPEN if i < 499 else Status.CLOSED,
            parent=f"b{i - 1:03}" if i else None,
        )
        for i in range(500)
    ]
    cache = FakeCache(rows)
    facts = SimpleNamespace(
        phase="bo",
        tasks=[],
        phase_file=SimpleNamespace(profile="lite", phase_lead="lead"),
    )
    actions = cron.decide(facts, Params([]), lambda _phase: cache)

    assert cache.list_calls == 1
    assert len(cache.closed) == 499
    assert not any(isinstance(action, Assign) for action in actions)


def test_full_native_cache_pass_closes_and_does_not_call_bd_on_path(
    tmp_path: Path, monkeypatch
) -> None:
    native = pytest.importorskip("bd_cache_rs")
    beads_dir = tmp_path / ".beads"
    beads_dir.mkdir()
    (beads_dir / "metadata.json").write_text(
        '{"dolt_database":"lite-pass","project_id":"lite-pass"}', encoding="utf-8"
    )
    timestamp = "2026-10-23T09:00:00Z"
    common = {
        "priority": 2,
        "issue_type": "task",
        "created_at": timestamp,
        "updated_at": timestamp,
        "labels": ["phase-bo"],
    }
    parent_child = {
        "issue_id": "child",
        "depends_on_id": "parent",
        "type": "parent-child",
        "created_at": timestamp,
        "created_by": "test",
        "metadata": "{}",
    }
    blocks_parent = {
        "issue_id": "released",
        "depends_on_id": "parent",
        "type": "blocks",
        "created_at": timestamp,
        "created_by": "test",
        "metadata": "{}",
    }
    seed = native.Cache(str(tmp_path), scopes=["bo"])
    try:
        seed.ingest_scope(
            "bo",
            [
                {"id": "parent", "title": "parent", "status": "open", **common},
                {
                    "id": "child",
                    "title": "child",
                    "status": "closed",
                    "dependencies": [parent_child],
                    **common,
                },
                {
                    "id": "released",
                    "title": "released",
                    "status": "open",
                    "assignee": "dev",
                    "dependencies": [blocks_parent],
                    **common,
                    "labels": ["phase-bo", "stage:dev"],
                },
            ],
            [
                {
                    "id": "released",
                    "title": "released",
                    "status": "open",
                    "priority": 2,
                    "issue_type": "task",
                    "created_at": timestamp,
                    "updated_at": timestamp,
                    "labels": ["phase-bo", "stage:dev"],
                    "blocked_by": ["parent"],
                }
            ],
            revision="r1",
        )
    finally:
        seed.close()

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "bd-calls.log"
    bd = bin_dir / "bd"
    bd.write_text(
        f"#!/bin/sh\nprintf 'called\\n' >> {shlex.quote(str(log))}\n",
        encoding="utf-8",
    )
    bd.chmod(0o755)
    monkeypatch.setenv("PATH", str(bin_dir))
    monkeypatch.chdir(tmp_path)
    facts = SimpleNamespace(
        phase="bo",
        tasks=[],
        phase_file=SimpleNamespace(profile="lite", phase_lead="lead"),
    )

    actions = cron.decide(facts, Params([("dev_template", "dev.xml")]))

    assert [action.bead_id for action in actions if isinstance(action, Assign)] == [
        "released"
    ]
    assert not log.exists() or log.read_text(encoding="utf-8") == ""
    verify = native.Cache(str(tmp_path), scopes=["bo"])
    try:
        assert verify.get("parent")["pending"] == 1
    finally:
        verify.close()


def test_shared_assign_pass_uses_native_cache_without_bd_cli(
    tmp_path: Path, monkeypatch
) -> None:
    native = pytest.importorskip("bd_cache_rs")
    beads_dir = tmp_path / ".beads"
    beads_dir.mkdir()
    (beads_dir / "metadata.json").write_text(
        '{"dolt_database":"shared-assign","project_id":"shared-assign"}',
        encoding="utf-8",
    )
    raw = native.Cache(str(tmp_path), scopes=["bo"])
    raw.ingest_scope(
        "bo",
        [
            {
                "id": "native-ready",
                "title": "native ready",
                "status": "open",
                "assignee": "dev",
                "priority": 1,
                "issue_type": "task",
                "created_at": "2026-10-23T09:00:00Z",
                "updated_at": "2026-10-23T09:00:00Z",
                "labels": ["phase-bo"],
            }
        ],
        [],
        revision="r1",
    )
    monkeypatch.setenv("PATH", "")
    cache = Cache("bo", raw)
    try:
        actions = cron.assign_pass(
            cache,
            [],
            lambda item, _context: Assign(
                f"assign:{item.id}",
                item.assignee,
                item.id,
                "t-test",
                AssignVars(item.id, "bo", "test"),
            ),
        )
        [assignment] = [action for action in actions if isinstance(action, Assign)]
        assert assignment.bead_id == "native-ready"
        assert assignment.template == "t-test"
    finally:
        cache.close_handle()


def test_script_declares_the_cron_timeout() -> None:
    assert cron.CRON_TIMEOUT_MS == 30000


def test_qa_assign_includes_the_checked_dev_beads_review_layer() -> None:
    rows = [
        bead("dev", status=Status.CLOSED, stage=Stage.DEV, branch="feature/change"),
        bead("parent"),
        bead("child", status=Status.CLOSED, parent="parent"),
        bead(
            "qa",
            stage=Stage.QA,
            assignee="qa",
            checked_bead="dev",
            blockers=("parent",),
        ),
    ]
    cache = FakeCache(rows)
    facts = SimpleNamespace(
        phase="bo",
        tasks=[],
        phase_file=SimpleNamespace(
            profile="lite",
            phase_lead="lead",
            key=lambda name: "owner/repo" if name == "repo" else None,
        ),
        stack=SimpleNamespace(
            stack=SimpleNamespace(
                layers=[SimpleNamespace(branch="feature/change", pr=53, head="a" * 40)]
            )
        ),
    )
    params = Params([("qa_template", "qa.xml")])

    actions = cron.decide(facts, params, lambda _phase: cache)
    [assignment] = [action for action in actions if isinstance(action, Assign)]

    assert assignment.bead_id == "qa"
    assert assignment.vars.review.repo == "owner/repo"
    assert assignment.vars.review.pr_number == 53
    assert assignment.vars.review.branch == "feature/change"
    assert assignment.vars.review.commit == "a" * 40


def test_cache_adapter_preserves_parent_edges_and_uses_guarded_close_write() -> None:
    class RawCache:
        def __init__(self) -> None:
            self.writes = []

        def list(self, phase: str) -> dict:
            assert phase == "bo"
            return {
                "rows": [
                    {
                        "bead": {
                            "id": "parent",
                            "status": "open",
                            "priority": 1,
                            "labels": [],
                            "branch": None,
                            "dependencies": [],
                        },
                        "blocked": [],
                    },
                    {
                        "bead": {
                            "id": "child",
                            "status": "closed",
                            "priority": 1,
                            "labels": ["stage:qa"],
                            "branch": None,
                            "dependencies": [
                                {"depends_on_id": "parent", "type": "parent-child"}
                            ],
                        },
                        "blocked": [],
                    },
                ]
            }

        def write(self, *args) -> dict:
            self.writes.append(args)
            return {"seq": 1}

        def close(self) -> None:
            pass

    raw = RawCache()
    cache = Cache("bo", raw)
    beads = cache.list()
    assert not isinstance(beads, Refusal)
    child = next(item for item in beads if item.id == "child")
    assert child.parent_id == "parent"
    parent = next(item for item in beads if item.id == "parent")

    assert cache.close(parent) is None
    assert raw.writes[0][1:5] == (
        "close",
        {"reason": "all child beads are closed"},
        {"status": "open", "assignee": ""},
        "atm-bd-lite-cron:bo:parent",
    )


def test_cache_open_does_not_require_bd_on_path(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / ".beads").mkdir()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PATH", "")
    calls = []

    class NativeCache:
        def __init__(self, root: str, **kwargs) -> None:
            calls.append((root, kwargs))

    monkeypatch.setattr(
        "atm_bd.beads.import_module", lambda name: SimpleNamespace(Cache=NativeCache)
    )

    cache = Cache.for_phase("bo")

    assert isinstance(cache, Cache)
    assert calls == [(str(tmp_path), {"scopes": ["bo"]})]


def test_native_cache_list_includes_parent_child_dependencies(tmp_path: Path) -> None:
    native = pytest.importorskip("bd_cache_rs")
    beads_dir = tmp_path / ".beads"
    beads_dir.mkdir()
    (beads_dir / "metadata.json").write_text(
        '{"dolt_database":"lite-test","project_id":"lite-test"}', encoding="utf-8"
    )
    raw = native.Cache(str(tmp_path), scopes=["bo"])
    timestamp = "2026-10-23T09:00:00Z"
    common = {
        "title": "test bead",
        "priority": 2,
        "issue_type": "task",
        "created_at": timestamp,
        "updated_at": timestamp,
        "labels": ["phase-bo"],
    }
    rows = [
        {"id": "parent", "status": "open", **common},
        {
            "id": "child",
            "status": "closed",
            "dependencies": [
                {
                    "issue_id": "child",
                    "depends_on_id": "parent",
                    "type": "parent-child",
                    "created_at": timestamp,
                    "created_by": "test",
                    "metadata": "{}",
                }
            ],
            **common,
        },
    ]
    try:
        raw.ingest_scope("bo", rows, [], revision="r1")
        beads = Cache("bo", raw).list()
        assert not isinstance(beads, Refusal)
        child = next(item for item in beads if item.id == "child")
        assert child.parent_id == "parent"
    finally:
        raw.close()


def test_landed_pass_journals_land_and_stack_after_recorded_prs_merge(monkeypatch):
    landing = sys.modules[cron.landed_pass.__module__]
    head = "a" * 40
    root = bead("root")
    stack = bead("stack", stage=Stage.STACK, parent="root")
    land = bead(
        "land", stage=Stage.LAND, assignee="lead", parent="root", blockers=("qa",)
    )
    qa = bead("qa", stage=Stage.QA, status=Status.CLOSED, parent="root")
    rows = [root, stack, land, qa]
    cache = FakeCache(rows)
    facts = SimpleNamespace(
        phase="bo",
        tasks=[TaskFact("land", "lead", TaskState.COMPLETE, "land")],
        phase_file=SimpleNamespace(
            key=lambda key: {"repo": "owner/repo", "root": "root"}.get(key)
        ),
        stack=SimpleNamespace(
            bead=SimpleNamespace(id="stack"),
            stack=SimpleNamespace(layers=[SimpleNamespace(pr=10, head=head)]),
        ),
    )
    monkeypatch.setattr(landing, "_merged_layers", lambda *_: True)
    reports, closed = landing.landed_pass(cache, rows, facts, set(), Path.cwd())
    assert reports == []
    assert closed == {"land"}
    assert cache.closed == ["land"]
    # A projected closed row is insufficient until bd confirms the write.
    rows = [
        replace(item, status=Status.CLOSED) if item.id == "land" else item
        for item in rows
    ]
    monkeypatch.setattr(
        landing,
        "BdCli",
        lambda *_: SimpleNamespace(show=lambda _: SimpleNamespace(status=Status.OPEN)),
    )
    assert landing.landed_pass(cache, rows, facts, set(), Path.cwd()) == ([], set())
    assert cache.closed == ["land"]
    monkeypatch.setattr(
        landing,
        "BdCli",
        lambda *_: SimpleNamespace(
            show=lambda _: SimpleNamespace(status=Status.CLOSED)
        ),
    )
    reports, stack_closed = landing.landed_pass(cache, rows, facts, set(), Path.cwd())
    assert reports == [] and stack_closed == {"stack"}
    assert cache.closed == ["land", "stack"]
    assert not any(
        isinstance(item, Assign)
        for item in cron.assign_pass(
            cache,
            facts.tasks,
            lambda item, _: (
                Assign(
                    "assign:land",
                    "lead",
                    "land",
                    "land.xml",
                    AssignVars("land", "bo", "lite", None),
                )
                if item.id == "land"
                else None
            ),
            beads=rows,
            closed_ids=closed,
        )
    )


def test_landed_pass_waits_for_merged_pr_and_completed_task(monkeypatch):
    landing = sys.modules[cron.landed_pass.__module__]
    rows = [
        bead("root"),
        bead("stack", stage=Stage.STACK, parent="root"),
        bead("land", stage=Stage.LAND, assignee="lead", parent="root"),
    ]
    cache = FakeCache(rows)
    phase_file = SimpleNamespace(
        key=lambda key: {"repo": "owner/repo", "root": "root"}.get(key)
    )
    stack = SimpleNamespace(
        bead=SimpleNamespace(id="stack"),
        stack=SimpleNamespace(layers=[SimpleNamespace(pr=10, head="a" * 40)]),
    )
    facts = SimpleNamespace(
        phase="bo",
        tasks=[TaskFact("land", "lead", TaskState.COMPLETE, "land")],
        phase_file=phase_file,
        stack=stack,
    )
    monkeypatch.setattr(landing, "_merged_layers", lambda *_: False)
    assert landing.landed_pass(cache, rows, facts, set(), Path.cwd()) == ([], set())
    assert cache.closed == []
    facts.tasks = [TaskFact("land", "lead", TaskState.ACTIVE, "land")]
    monkeypatch.setattr(
        landing,
        "_merged_layers",
        lambda *_: pytest.fail("active task must not be closed"),
    )
    assert landing.landed_pass(cache, rows, facts, set(), Path.cwd()) == ([], set())
    assert cache.closed == []


def test_stack_is_protected_from_parent_close_until_landing():
    rows = [
        bead("root"),
        bead("stack", stage=Stage.STACK, parent="root"),
        bead("child", status=Status.CLOSED, parent="stack"),
    ]
    cache = FakeCache(rows)
    reports, closed = cron.close_pass(cache, rows, protected_ids=frozenset({"stack"}))
    assert reports == [] and closed == set() and cache.closed == []


def test_merged_stack_provider_checks_all_prs_and_recorded_heads(monkeypatch, tmp_path):
    import json
    import subprocess

    landing = sys.modules[cron.landed_pass.__module__]
    head = "a" * 40
    layers = [SimpleNamespace(pr=1, head=head), SimpleNamespace(pr=2, head=head)]
    response = {
        "data": {
            "repository": {
                f"p{i}": {
                    "state": "MERGED",
                    "headRefOid": head,
                    "mergeCommit": {"oid": "b" * 40},
                }
                for i in range(2)
            }
        }
    }
    calls = []

    def run(args, **kwargs):
        calls.append(args)
        return subprocess.CompletedProcess(args, 0, json.dumps(response), "")

    monkeypatch.setattr(landing.subprocess, "run", run)
    assert landing._merged_layers(tmp_path, "owner/repo", layers)
    assert (
        len(calls) == 1
        and "pullRequest(number: 1)" in calls[0][4]
        and "pullRequest(number: 2)" in calls[0][4]
    )
    response["data"]["repository"]["p1"]["state"] = "OPEN"
    assert not landing._merged_layers(tmp_path, "owner/repo", layers)
    response["data"]["repository"]["p1"]["state"] = "MERGED"
    response["data"]["repository"]["p1"]["headRefOid"] = "c" * 40
    with pytest.raises(ValueError, match="does not match"):
        landing._merged_layers(tmp_path, "owner/repo", layers)


def test_decide_filters_outside_beads_but_preserves_external_blockers():
    rows = [
        bead("inside", stage=Stage.DEV, assignee="dev", blockers=("outside",)),
        bead("outside", stage=Stage.DEV, assignee="dev"),
    ]
    cache = FakeCache(rows)
    facts = SimpleNamespace(
        phase="bo",
        tasks=[],
        beads=[SimpleNamespace(id="inside")],
        phase_file=SimpleNamespace(profile="lite", phase_lead="lead"),
    )
    actions = cron.decide(facts, Params([("dev_template", "dev.xml")]), lambda _: cache)
    assert [action.bead_id for action in actions if isinstance(action, Assign)] == []
    assert "outside" not in cache.closed
