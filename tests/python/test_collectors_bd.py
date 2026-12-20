"""One test per row of the bd collector table, plus no cache, whole-file replacement and bad output."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from atm_bd.collectors import bd
from atm_bd.orchestration.command import Output
from atm_bd.orchestration.result import Err, Ok, Timeout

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
