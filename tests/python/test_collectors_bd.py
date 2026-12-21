"""One test per row of the bd collector table, plus no cache, whole-file replacement and bad output."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from atm_bd.collectors import bd
from atm_bd.orchestration.command import Output
from atm_bd.orchestration.result import CommandFailed, Err, Ok, Timeout

NOW = datetime(2026, 12, 20, 18, 0, tzinfo=UTC)
ROWS = [
    {"id": "p", "status": "open", "dependencies": []},
    {"id": "p.1", "status": "open", "parent": "p", "dependencies": []},
]


def runner(listed, ready):
    def run(argv, fix, **_):
        value = listed if "list" in argv else ready
        if value is None:
            return Err(Timeout("timeout", tuple(argv), 30, fix))
        return Ok(Output(0, json.dumps(value)))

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


# Root check and deadline (Rand 2026-12-20, bd.py docstring): show runs in parallel only without a cache file, and
# every call gets the time left before the deadline; none starts past it.
ROOT = "abd-phase-x"


def recording(listed, ready, show, seen):
    def run(argv, fix, timeout_s=None, **_):
        seen.append((argv[2], timeout_s))
        value = {"list": listed, "ready": ready, "show": show}[argv[2]]
        if isinstance(value, Err):
            return value
        if value is None:
            return Err(Timeout("timeout", tuple(argv), 30, fix))
        return Ok(Output(0, json.dumps(value)))

    return run


def root_state(tmp_path, listed, show, seen=None):
    seen = [] if seen is None else seen
    run = recording(listed, [], show, seen)
    return bd.collect("x", ROOT, tmp_path, runner=run, now=NOW, deadline=100.0, clock=lambda: 90.0).data["root"]


def failed(stderr):
    return Err(CommandFailed("command_failed", ("bd",), 1, stderr, "fix"))


def test_no_cache_show_runs_in_parallel_and_names_a_missing_root(tmp_path):
    seen = []
    ambiguous = failed('Error fetching abd-phase-x: ambiguous issue ID: "abd-phase-x" matches 4 issues')
    assert root_state(tmp_path, None, ambiguous, seen) == "missing"
    assert sorted(seen) == [("list", 10.0), ("ready", 10.0), ("show", 10.0)]


def test_show_reply_with_another_id_is_missing(tmp_path):
    assert root_state(tmp_path, ROWS, [{"id": "abd-phase-x.1", "labels": ["phase-x"]}]) == "missing"


def test_show_unlabeled_root(tmp_path):
    assert root_state(tmp_path, ROWS, [{"id": ROOT, "labels": []}]) == "unlabeled"


def test_show_timeout_is_undetermined(tmp_path):
    assert root_state(tmp_path, ROWS, None) == "undetermined"


def test_cache_and_root_in_rows_makes_no_show_call(tmp_path):
    seed(tmp_path, ROWS)
    seen = []
    assert root_state(tmp_path, [{"id": ROOT, "status": "open"}], None, seen) == "present"
    assert [name for name, _ in seen if name == "show"] == []


def test_cache_and_list_without_root_shows_within_time_left(tmp_path):
    seed(tmp_path, ROWS)
    seen = []
    assert root_state(tmp_path, ROWS, [{"id": ROOT, "labels": ["phase-x"]}], seen) == "present"
    assert ("show", 10.0) in seen


def test_cache_and_failed_list_makes_no_show_call(tmp_path):
    seed(tmp_path, ROWS)
    seen = []
    assert root_state(tmp_path, None, None, seen) == "undetermined"
    assert [name for name, _ in seen if name == "show"] == []


def test_no_call_starts_past_the_deadline(tmp_path):
    seen = []
    run = recording(ROWS, [], None, seen)
    data = bd.collect("x", ROOT, tmp_path, runner=run, now=NOW, deadline=100.0, clock=lambda: 100.0).data
    assert seen == [] and data["root"] == "undetermined"
    assert all("not started" in failure.error for failure in data["failures"])


# Coordinator: the fix names the failure kind.
def test_fix_text_per_failure_kind(tmp_path):
    late = collect(tmp_path, None, []).data["failures"][0]
    assert late.fix.startswith("bd did not answer within 30s: ")
    run = recording(failed("invalid connection"), [], None, [])
    dropped = bd.collect("x", ROOT, tmp_path, runner=run, now=NOW).data["failures"][0]
    assert dropped.fix == "bd failed: retry; if it repeats run bd doctor"

    def garbage(argv, fix, **_):
        return Ok(Output(0, "not json"))

    bad = bd.collect("x", ROOT, tmp_path, runner=garbage, now=NOW).data["failures"][0]
    assert bad.fix.startswith("bd returned invalid JSON: ")
