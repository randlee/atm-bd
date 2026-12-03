"""Deterministic tests for cache-driven lite cron planning and writes."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

from atm_bd import cron as cron_impl
from atm_bd.beads import Cache, CachedBead
from atm_bd_types import Assign, ErrorId, Params, Refusal, Stage, Status

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "atm-bd-cron.py"
SPEC = importlib.util.spec_from_file_location("lite_cron", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
cron = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = cron
SPEC.loader.exec_module(cron)
assert cron.plan is cron_impl.plan


def bead(
    bead_id: str,
    *,
    status: Status = Status.OPEN,
    stage: Stage = Stage.OTHER,
    parent: str | None = None,
    blockers: tuple[str, ...] = (),
) -> CachedBead:
    return CachedBead(bead_id, status, stage, None, parent, None, blockers)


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

    def close(self, item: CachedBead) -> Refusal | None:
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
        bead("released", stage=Stage.DEV, blockers=("parent",)),
    ]
    cache = FakeCache(rows, {"parent"})
    facts = SimpleNamespace(
        phase="bo", tasks=[], phase_file=SimpleNamespace(profile="lite")
    )
    params = Params([("dev_agent", "dev"), ("dev_template", "dev.xml")])

    actions = cron.decide(facts, params, lambda _phase: cache)

    assert cache.closed == ["parent"]
    assert cache.did_close
    assert not any(isinstance(action, Assign) for action in actions)
    assert any(
        action.bead_id == "parent" for action in actions if hasattr(action, "bead_id")
    )


def test_successful_close_assigns_only_beads_released_in_this_pass() -> None:
    rows = [
        bead("parent"),
        bead("child", status=Status.CLOSED, parent="parent"),
        bead("released", stage=Stage.FIX, blockers=("parent",)),
        bead("unrelated", stage=Stage.DEV),
    ]
    cache = FakeCache(rows)
    facts = SimpleNamespace(
        phase="bo", tasks=[], phase_file=SimpleNamespace(profile="lite")
    )
    params = Params([("dev_agent", "dev"), ("dev_template", "dev.xml")])

    actions = cron.decide(facts, params, lambda _phase: cache)

    assert cache.closed == ["parent"]
    assert [action.bead_id for action in actions if isinstance(action, Assign)] == [
        "released"
    ]


def test_500_bead_fixture_uses_bounded_graph_work() -> None:
    rows = [
        bead(
            f"b{i:03}",
            status=Status.OPEN if i < 499 else Status.CLOSED,
            parent=f"b{i - 1:03}" if i else None,
        )
        for i in range(500)
    ]
    planned = cron.plan(rows)
    parent_edges = 499

    assert len(planned.close_ids) == 499
    assert planned.work_units <= 4 * 500 + 2 * parent_edges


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
        phase="bo", tasks=[], phase_file=SimpleNamespace(profile="lite")
    )
    actions = cron.decide(facts, Params([]), lambda _phase: cache)

    assert cache.list_calls == 1
    assert len(cache.closed) == 499
    assert not any(isinstance(action, Assign) for action in actions)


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
                            "labels": [],
                            "dependencies": [],
                        },
                        "blocked": [],
                    },
                    {
                        "bead": {
                            "id": "child",
                            "status": "closed",
                            "labels": ["stage:qa"],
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
