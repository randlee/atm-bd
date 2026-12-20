"""One test per row of the bd collector table, plus no cache, whole-file replacement and bad output."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from atm_bd.collectors import bd
from atm_bd.orchestration.command import Output

NOW = datetime(2026, 12, 20, 18, 0, tzinfo=UTC)
ROWS = [
    {"id": "p", "status": "open", "dependencies": []},
    {"id": "p.1", "status": "open", "parent": "p", "dependencies": []},
]


def runner(listed, ready, show=None, calls=None):
    def run(argv, timeout_s=None, **_):
        if calls is not None:
            calls.append((argv[2], timeout_s))
        if argv[2] == "show":
            return Output(0, json.dumps(show)) if show is not None else Output(1, "", "Error: not found")
        value = listed if "list" in argv else ready
        if value is None:
            return Output(None, "", f"timed out after {30}s")
        return Output(0, json.dumps(value))

    return run


def collect(tmp_path, listed, ready):
    return bd.collect("x", "abd-phase-x", tmp_path, runner=runner(listed, ready), now=NOW)


def cache(tmp_path):
    return tmp_path / ".atm-bd" / "bead-queues" / "abd-phase-x.beads.json"


def seed(tmp_path, rows):
    cache(tmp_path).parent.mkdir(parents=True)
    cache(tmp_path).write_text(json.dumps({"rows": rows, "read_at": "2026-12-20T17:00:00+00:00"}))


def test_list_ok_ready_ok(tmp_path):
    data = collect(tmp_path, ROWS, [ROWS[1]]).data
    assert (data["ready"], data["ready_source"], data["stale"]) == ({"p.1"}, "bd", False)
    assert json.loads(cache(tmp_path).read_text())["rows"] == ROWS


def test_list_ok_ready_timeout(tmp_path):
    result = collect(tmp_path, ROWS, None)
    assert result.data["ready_source"] == "computed" and result.data["rows"] == ROWS
    assert result.failure and "bd doctor" in result.failure.fix
    assert cache(tmp_path).exists()


def test_list_timeout_ready_ok(tmp_path):
    seed(tmp_path, ROWS)
    data = collect(tmp_path, None, [ROWS[0]]).data
    assert (data["rows"], data["stale"], data["ready"], data["ready_source"]) == (ROWS, True, {"p"}, "bd")
    assert data["read_at"] == "2026-12-20T17:00:00+00:00"


def test_both_timeout_uses_cached_rows(tmp_path):
    seed(tmp_path, ROWS)
    data = collect(tmp_path, None, None).data
    assert data["stale"] and data["ready_source"] == "computed" and len(data["failures"]) == 2
    assert json.loads(cache(tmp_path).read_text())["read_at"] == "2026-12-20T17:00:00+00:00"


def test_no_cache_and_list_timeout(tmp_path):
    data = collect(tmp_path, None, None).data
    assert data["rows"] is None and data["ready"] is None


def test_success_replaces_whole_file(tmp_path):
    seed(tmp_path, [{"id": "old", "status": "open"}])
    collect(tmp_path, ROWS, [])
    assert json.loads(cache(tmp_path).read_text()) == {"rows": ROWS, "read_at": NOW.isoformat(timespec="seconds")}
    assert sorted(p.name for p in cache(tmp_path).parent.iterdir()) == [".gitignore", "abd-phase-x.beads.json"]


def test_rows_without_ids_are_a_failure(tmp_path):
    result = collect(tmp_path, [{"status": "open"}], [])
    assert result.failure and "ids" in result.failure.error and not cache(tmp_path).exists()


class Clock:
    """A fake time.monotonic: each call returns the next value."""

    def __init__(self, *values: float) -> None:
        self.values = list(values)

    def __call__(self) -> float:
        return self.values.pop(0)


def test_no_cache_runs_show_in_parallel_and_reports_the_missing_root(tmp_path):
    calls: list = []
    run = runner(None, None, calls=calls)
    data = bd.collect("x", "abd-phase-x", tmp_path, 30, run, NOW, deadline=110.0, clock=Clock(100.0)).data
    assert data["root"] == "missing" and sorted(calls) == [("list", 10.0), ("ready", 10.0), ("show", 10.0)]


def test_cache_skips_show_unless_list_succeeded_without_the_root(tmp_path):
    seed(tmp_path, ROWS)
    calls: list = []
    with_root = [*ROWS, {"id": "abd-phase-x", "status": "open"}]
    clock = Clock(100.0)
    bd.collect("x", "abd-phase-x", tmp_path, 30, runner(with_root, [], calls=calls), NOW, deadline=110.0, clock=clock)
    assert sorted(name for name, _ in calls) == ["list", "ready"]  # the root is in the rows: no show
    calls.clear()
    run = runner(ROWS, [], [{"id": "abd-phase-x", "labels": []}], calls)
    data = bd.collect("x", "abd-phase-x", tmp_path, 30, run, NOW, deadline=110.0, clock=Clock(100.0, 104.0)).data
    assert data["root"] == "unlabeled" and ("show", 6.0) in calls  # only the time left before the deadline


def test_no_time_left_starts_no_call_and_leaves_the_root_undetermined(tmp_path):
    seed(tmp_path, ROWS)
    calls: list = []
    run = runner(ROWS, [], calls=calls)
    data = bd.collect("x", "abd-phase-x", tmp_path, 30, run, NOW, deadline=110.0, clock=Clock(100.0, 111.0)).data
    assert data["root"] == "undetermined" and [name for name, _ in calls if name == "show"] == []
    calls.clear()
    data = bd.collect("x", "abd-phase-x", tmp_path, 30, run, NOW, deadline=110.0, clock=Clock(112.0)).data
    assert calls == [] and data["stale"] and "not started" in data["failures"][0].error  # cached rows returned
