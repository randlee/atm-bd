"""One test per row of the bd collector table, plus no cache, whole-file replacement and bad output."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest
from atm_bd.collectors import bd
from atm_bd.command import CommandFailed, Err, Ok, Output, Timeout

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


@pytest.mark.records("REQ-ABD-0092")
def test_list_ok_ready_ok(tmp_path):
    data = collect(tmp_path, ROWS, [ROWS[1]]).data
    assert (data["ready"], data["ready_source"], data["stale"]) == ({"p.1"}, "bd", None)
    assert json.loads(cache(tmp_path).read_text())["rows"] == ROWS


@pytest.mark.records("REQ-ABD-0092")
def test_list_ok_ready_timeout(tmp_path):
    result = collect(tmp_path, ROWS, None)
    assert result.data["ready_source"] == "computed" and result.data["rows"] == ROWS
    assert result.failure and "bd doctor" in result.failure.fix
    assert cache(tmp_path).exists()


@pytest.mark.records("REQ-ABD-0093")
def test_list_timeout_ready_ok(tmp_path):
    seed(tmp_path, ROWS)
    data = collect(tmp_path, None, [ROWS[0]]).data
    assert (data["rows"], data["stale"], data["ready"], data["ready_source"]) == (ROWS, 3600, {"p"}, "bd")
    assert data["read_at"] == "2026-12-20T17:00:00+00:00"


@pytest.mark.records("REQ-ABD-0093")
def test_both_timeout_uses_cached_rows(tmp_path):
    seed(tmp_path, ROWS)
    data = collect(tmp_path, None, None).data
    assert data["stale"] == 3600 and data["ready_source"] == "computed" and len(data["failures"]) == 2
    assert json.loads(cache(tmp_path).read_text())["read_at"] == "2026-12-20T17:00:00+00:00"


@pytest.mark.records("REQ-ABD-0093")
def test_stale_is_cache_age_and_none_when_fresh(tmp_path):
    cache(tmp_path).parent.mkdir(parents=True)
    cache(tmp_path).write_text(json.dumps({"rows": ROWS}))
    assert collect(tmp_path, None, None).data["stale"] == "?"
    assert collect(tmp_path, ROWS, None).data["stale"] is None


def test_no_cache_and_list_timeout(tmp_path):
    data = collect(tmp_path, None, None).data
    assert data["rows"] is None and data["ready"] is None


@pytest.mark.records("REQ-ABD-0093")
def test_success_replaces_whole_file(tmp_path):
    seed(tmp_path, [{"id": "old", "status": "open"}])
    collect(tmp_path, ROWS, [])
    assert json.loads(cache(tmp_path).read_text()) == {
        "rows": ROWS,
        "cleared": [],
        "read_at": NOW.isoformat(timespec="seconds"),
    }
    assert sorted(p.name for p in cache(tmp_path).parent.iterdir()) == [".gitignore", "abd-phase-x.beads.json"]


@pytest.mark.records("REQ-ABD-0093")
def test_rows_without_ids_are_a_failure(tmp_path):
    result = collect(tmp_path, [{"status": "open"}], [])
    assert result.failure and "ids" in result.failure.error and not cache(tmp_path).exists()


def recording(replies):
    """argv verb -> reply (an Ok/Err, or a list to wrap as JSON); records each call's timeout_s by verb."""
    seen: dict[str, float] = {}

    def run(argv, fix, *, timeout_s, **_):
        verb = argv[2]
        seen[verb] = timeout_s
        reply = replies[verb]
        return reply if isinstance(reply, (Ok, Err)) else Ok(Output(0, json.dumps(reply)))

    return run, seen


@pytest.mark.records("REQ-ABD-0094")
def test_each_call_gets_the_time_left_never_more_than_timeout(tmp_path):
    # Owner: a hook has 2.5 s and a cron 30 s, so the caller sets the deadline from its own context.
    run, seen = recording({"list": ROWS, "ready": [], "show": [ROWS[0]]})
    bd.collect("x", "p", tmp_path, timeout_s=30, runner=run, now=NOW, deadline=2.5, clock=lambda: 0.0)
    assert seen == {"list": 2.5, "ready": 2.5, "show": 2.5}
    run, seen = recording({"list": ROWS, "ready": [], "show": [ROWS[0]]})
    bd.collect("x", "p", tmp_path, timeout_s=30, runner=run, now=NOW, deadline=1000.0, clock=lambda: 0.0)
    assert seen["list"] == 30


@pytest.mark.records("REQ-ABD-0094")
def test_no_time_left_is_not_run_and_counts_as_timed_out(tmp_path):
    run, seen = recording({})
    data = bd.collect("x", "p", tmp_path, runner=run, now=NOW, deadline=5.0, clock=lambda: 5.0).data
    assert seen == {} and data["rows"] is None and data["root"] == "undetermined"
    assert all("timed out after 0s" in failure.error for failure in data["failures"])


def root_state(tmp_path, listed, shown):
    run, seen = recording({"list": listed, "ready": [], "show": shown})
    data = bd.collect("x", "p", tmp_path, runner=run, now=NOW, deadline=10.0, clock=lambda: 0.0).data
    return data["root"], data["root_row"], "show" in seen


def failed(stderr):
    return Err(CommandFailed("command_failed", (), 1, stderr, "fix"))


@pytest.mark.records("REQ-ABD-0096")
def test_root_ok_when_list_has_it(tmp_path):
    assert root_state(tmp_path, ROWS, [ROWS[0]])[0] == "ok"


@pytest.mark.records("REQ-ABD-0096")
def test_root_missing_on_not_found_ambiguous_or_another_id(tmp_path):
    # Owner: bd matches id prefixes, so "ambiguous" or an id that is not exactly the root means missing.
    for shown in (failed("Issue p not found"), failed("ambiguous id p"), [{"id": "p2"}]):
        assert root_state(tmp_path, ROWS[1:], shown)[0] == "missing"


@pytest.mark.records("REQ-ABD-0096")
def test_root_unlabeled_when_show_finds_what_list_lacks(tmp_path):
    state, row, _ = root_state(tmp_path, ROWS[1:], [ROWS[0]])
    assert (state, row) == ("unlabeled", ROWS[0])


@pytest.mark.records("REQ-ABD-0096")
def test_root_undetermined_when_show_times_out(tmp_path):
    assert root_state(tmp_path, ROWS[1:], Err(Timeout("timeout", (), 30, "fix")))[0] == "undetermined"


@pytest.mark.records("REQ-ABD-0096")
def test_with_cache_show_runs_only_when_list_lacks_the_root(tmp_path):
    # Owner: with a cache file, show runs only if list succeeded and the root is not in its rows.
    seed_p = tmp_path / ".atm-bd" / "bead-queues" / "p.beads.json"
    seed_p.parent.mkdir(parents=True)
    seed_p.write_text(json.dumps({"rows": ROWS, "read_at": "t"}))
    assert root_state(tmp_path, ROWS, [ROWS[0]]) == ("ok", None, False)
    assert root_state(tmp_path, ROWS[1:], failed("Issue p not found")) == ("missing", None, True)
    seed_p.write_text(json.dumps({"rows": ROWS, "read_at": "t"}))
    assert root_state(tmp_path, Err(Timeout("timeout", (), 30, "fix")), [ROWS[0]]) == ("ok", None, False)


@pytest.mark.records("REQ-ABD-0093")
@pytest.mark.parametrize(
    "bad",
    [
        Err(Timeout("timeout", (), 30, "fix")),
        Ok(Output(0, "not json")),
        Ok(Output(0, '[{"status":"open"}]')),
    ],
)
def test_failed_or_invalid_list_keeps_cache_identical(tmp_path, bad):
    seed(tmp_path, ROWS)
    before = cache(tmp_path).read_bytes()
    run, _ = recording({"list": bad, "ready": [], "show": []})
    result = bd.collect("x", "abd-phase-x", tmp_path, runner=run, now=NOW)
    assert result.failure and result.data["rows"] == ROWS
    assert cache(tmp_path).read_bytes() == before


@pytest.mark.records("REQ-ABL-0038")
def test_scoped_batch_uses_collector_and_deadline(tmp_path):
    seen = []

    def run(argv, fix, *, timeout_s, **kw):
        seen.append((argv, timeout_s))
        return Ok(Output(0, json.dumps(ROWS)))

    result = bd.collect("x", "p", tmp_path, ids=["p", "p.1"], runner=run, deadline=2.5, clock=lambda: 0)
    assert result.data["rows"] == ROWS and result.failure is None
    assert seen == [(["bd", "show", "p", "p.1", "--json"], 2.5)]


@pytest.mark.records("REQ-ABD-0095")
def test_runner_error_is_a_failure_with_fix(tmp_path):
    def fail(argv, fix, **kwargs):
        return Err(CommandFailed("command_failed", tuple(argv), 1, "controlled failure", fix))

    result = bd.collect("x", "p", tmp_path, runner=fail, with_ready=False)
    assert result.data["rows"] is None
    assert "controlled failure" in result.failure.error and "bd doctor" in result.failure.fix


@pytest.mark.records("REQ-ABD-0092", "REQ-ABD-0093")
def test_ready_success_records_cleared_outside_blockers(tmp_path):
    row = {
        "id": "p",
        "status": "open",
        "dependencies": [{"issue_id": "p", "depends_on_id": "outside", "type": "blocks"}],
    }
    result = collect(tmp_path, [row], [row])
    assert result.data["cleared"] == ["outside"]
    assert json.loads(cache(tmp_path).read_text())["cleared"] == ["outside"]


@pytest.mark.records("REQ-ABD-0092", "REQ-ABD-0093")
def test_ready_failure_preserves_previous_cleared(tmp_path):
    row = {
        "id": "p",
        "status": "open",
        "dependencies": [{"issue_id": "p", "depends_on_id": "outside", "type": "blocks"}],
    }
    cache(tmp_path).parent.mkdir(parents=True)
    cache(tmp_path).write_text(json.dumps({"rows": [], "cleared": ["outside"], "read_at": "2026-12-20T17:00:00+00:00"}))
    result = collect(tmp_path, [row], None)
    assert result.data["cleared"] == ["outside"] and result.data["ready"] == {"p"}
    assert json.loads(cache(tmp_path).read_text())["cleared"] == ["outside"]


@pytest.mark.records("REQ-ABD-0092", "REQ-ABD-0093")
def test_ready_row_dependencies_are_used_when_list_row_is_sparse(tmp_path):
    listed = {"id": "p", "status": "open"}
    ready = {**listed, "dependencies": [{"issue_id": "p", "depends_on_id": "outside", "type": "blocks"}]}
    assert collect(tmp_path, [listed], [ready]).data["cleared"] == ["outside"]
