"""Deterministic tests for cache-driven lite cron planning and writes."""

from __future__ import annotations

import importlib.util
import json
import shlex
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from atm_bd import cron as cron_impl
from atm_bd.beads import Cache, CachedBead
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


@pytest.fixture(autouse=True)
def mock_tick_external_reads(monkeypatch):
    monkeypatch.setattr(cron, "_assignment_store", lambda cache, phase: cache)
    monkeypatch.setattr(cron, "prepare_assignment", lambda *_args: True)
    monkeypatch.setattr(
        cron.shared_atm,
        "read_task_limits",
        lambda *_args: {"ab-quality": 3},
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
    worktree: str | None = "/tmp/lite-work",
    base_commit: str | None = "0123456789abcdef0123456789abcdef01234567",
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
        worktree,
        base_commit,
    )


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

    def close(self, item: CachedBead) -> Refusal | None:
        self.closed.append(item.id)
        if item.id in self.fail:
            return Refusal(ErrorId.BEAD_RACED, bead=item.id, reason="changed")
        return None

    def close_handle(self) -> None:
        self.did_close = True


def test_ready_staged_bead_without_assignee_reports_params_error() -> None:
    cache = FakeCache([bead("unassigned", stage=Stage.DEV)])
    facts = SimpleNamespace(
        phase="bo",
        tasks=[],
        stack=None,
        phase_file=SimpleNamespace(
            profile="lite", phase_lead="lead", key=lambda _name: None
        ),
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


def test_missing_assignment_metadata_skips_only_that_bead_and_tick_continues() -> None:
    bad = bead("bad", stage=Stage.DEV, assignee="dev", worktree=None)
    good = bead("good", stage=Stage.DEV, assignee="dev", worktree="/tmp/good")
    facts = SimpleNamespace(
        phase="bo",
        tasks=[],
        phase_file=SimpleNamespace(
            profile="lite", phase_lead="lead", key=lambda _name: None
        ),
        stack=None,
    )
    actions = cron.decide(
        facts,
        Params([("dev_template", "dev.xml")]),
        lambda _: FakeCache([bad, good]),
    )
    assert [type(action) for action in actions] == [Report, Assign]
    assert actions[0].bead_id == "bad"
    assert actions[1].bead_id == "good"
    assert actions[1].vars.worktree_path == "/tmp/good"
    assert actions[1].vars.base_commit == good.base_commit


def test_assignment_uses_current_stack_head_as_base_commit() -> None:
    item = bead("dev", stage=Stage.DEV, assignee="dev", base_commit="poured-base")
    facts = SimpleNamespace(
        phase="bo",
        tasks=[],
        phase_file=SimpleNamespace(
            profile="lite",
            phase_lead="lead",
            key=lambda name: {"team": "team", "root": None}.get(name),
        ),
        stack=SimpleNamespace(
            stack=SimpleNamespace(layers=[SimpleNamespace(head="current-top-head")])
        ),
    )
    actions = cron.decide(
        facts, Params([("dev_template", "dev.xml")]), lambda _: FakeCache([item])
    )
    [action] = actions
    assert isinstance(action, Assign)
    assert action.vars.base_commit == "current-top-head"
    assert action.vars.worktree_path == item.worktree


def test_lite_takes_the_roster_limits_of_the_phase_files_team_and_only_the_phase_epics_beads(
    monkeypatch,
) -> None:
    seen = []
    monkeypatch.setenv("ATM_TEAM", "wrong-team")
    monkeypatch.setattr(
        cron.shared_atm,
        "read_task_limits",
        lambda team, *_args: seen.append(team) or {"qa": 3},
    )
    rows = [
        bead(f"q{n}", stage=Stage.QA, assignee="qa", parent="epic") for n in range(7)
    ]
    cache = FakeCache(
        [bead("epic"), *rows, bead("outside", stage=Stage.DEV, assignee="dev")]
    )
    facts = SimpleNamespace(
        phase="g",
        tasks=[],
        stack=None,
        phase_file=SimpleNamespace(
            profile="lite",
            key=lambda name: {"team": "phase-team", "root": "epic"}.get(name),
        ),
    )

    cron.decide(facts, Params([]), lambda _: cache)

    assert seen == ["phase-team"]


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
        stack=None,
        phase_file=SimpleNamespace(
            profile="lite", phase_lead="lead", key=lambda _name: None
        ),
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
        "metadata": json.dumps(
            {
                "worktree": "/tmp/native-fixture",
                "base_commit": "0123456789abcdef0123456789abcdef01234567",
            }
        ),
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
                    "metadata": {
                        "worktree": "/tmp/native-ready",
                        "base_commit": "0123456789abcdef0123456789abcdef01234567",
                    },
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
        stack=None,
        phase_file=SimpleNamespace(
            profile="lite", phase_lead="lead", key=lambda _name: None
        ),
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


def test_shared_pass_uses_native_cache_without_bd_cli(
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
                "metadata": {
                    "worktree": "/tmp/native-ready",
                    "base_commit": "0123456789abcdef0123456789abcdef01234567",
                },
            }
        ],
        [],
        revision="r1",
    )
    monkeypatch.setenv("PATH", "")
    cache = Cache("bo", raw)
    try:
        actions = cron.cron_pass.run(
            cache,
            [],
            lambda item, _by_id: Assign(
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


def test_an_unread_roster_never_blocks_assignment(monkeypatch) -> None:
    monkeypatch.setattr(cron.shared_atm, "read_task_limits", lambda *_args: {})
    cache = FakeCache([bead("a", stage=Stage.DEV, assignee="dev")])
    facts = SimpleNamespace(
        phase="bo",
        tasks=[],
        stack=None,
        phase_file=SimpleNamespace(
            profile="lite", phase_lead="lead", key=lambda _name: None
        ),
    )
    actions = cron.decide(facts, Params([("dev_template", "dev.xml")]), lambda _: cache)
    assert [(action.to, action.bead_id) for action in actions] == [("dev", "a")]
