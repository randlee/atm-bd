"""Cron preserves actionable, typed failures at its external boundaries."""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from atm_bd import cron, cron_collect
from atm_bd.cron_errors import CronFailure
from atm_bd_types import ErrorId, Refusal


def test_an_unreadable_policy_file_gives_no_params_and_never_stops_the_tick(tmp_path: Path) -> None:
    assert cron_collect.load_params(tmp_path).text("dev_template") is None  # no file
    (tmp_path / "policy.toml").write_text('[params]\nwrong = true\ndev_template = "dev.xml.j2"\n')
    params = cron_collect.load_params(tmp_path)
    assert params.text("dev_template") == "dev.xml.j2" and params.text("wrong") is None


def test_phase_failure_is_a_typed_refusal_and_cron_stop_never_stops(monkeypatch, tmp_path: Path) -> None:
    refusal = Refusal(ErrorId.PHASE_UNREADABLE, path="phase", reason="bad toml")
    monkeypatch.setattr("atm_bd.store.phase.PhaseFilesCli.load", lambda *_: refusal)
    monkeypatch.setitem(sys.modules, "atm_bd.store.cache", SimpleNamespace(CacheStore=object))
    tick = cron.handle_cron({"hook": "cron.tick", "phase": "lite", "caller": {"identity": "lead"}}, tmp_path)
    assert "PHASE_UNREADABLE" in tick["message"]
    assert "Fix the phase file and installed lite profile, then retry." in tick["message"]
    # No self-stop: the cron ends only at `atm-bd stop`, whatever the phase's state.
    assert cron.handle_cron({"hook": "cron.stop", "phase": "lite"}, tmp_path) == {"stop": False}


@pytest.mark.parametrize(
    ("sync_report", "rows", "list_error", "expected"),
    [
        (
            {"deferred": True, "outage": None},
            [],
            None,
            {
                "result": "pass-through",
                "cron-output": [
                    {
                        "kind": "message",
                        "body": "cache sync deferred after 4s; no decisions this tick; next tick retries",
                    }
                ],
            },
        ),
        (
            {"deferred": False, "outage": None},
            [{"bead": {"id": "root", "status": "open", "priority": 1}, "blocked": None}],
            None,
            {
                "result": "pass-through",
                "cron-output": [
                    {
                        "kind": "message",
                        "body": "cache sync deferred after 4s; no decisions this tick; next tick retries",
                    }
                ],
            },
        ),
        (
            {"deferred": False, "outage": None},
            [
                {"bead": {"id": "root", "status": "open", "priority": 1}, "blocked": None},
                {"bead": {"id": "bad", "status": "corrupt", "priority": 1}, "blocked": []},
            ],
            None,
            (
                "CACHE_UNAVAILABLE: phase=lite, reason=unknown cached status 'corrupt' "
                "Check the beads cache and journal, then retry."
            ),
        ),
        (
            {"deferred": False, "outage": {"last_error": "BD_CACHE.BD_UNAVAILABLE: auth denied"}},
            [],
            None,
            (
                "CACHE_UNAVAILABLE: phase=lite, reason=BD_CACHE.BD_UNAVAILABLE: auth denied "
                "Check the beads cache and journal, then retry."
            ),
        ),
    ],
    ids=("deferred", "stale-base-cut", "malformed-row", "outage"),
)
def test_tick_sync_gate_reports_deferral_or_full_typed_failure(sync_report, rows, list_error, expected) -> None:
    class Cache:
        def sync(self, *_):
            return sync_report

        def list(self, *_):
            if list_error is not None:
                raise list_error
            return {"rows": rows, "outage": None}

    store = SimpleNamespace(drain=list, cache=Cache())
    if isinstance(expected, dict):
        assert cron._tick_sync_gate("lite", store, 4) == expected
    else:
        with pytest.raises(CronFailure) as caught:
            cron._tick_sync_gate("lite", store, 4)
        assert caught.value.message() == expected


def test_non_numeric_cron_sync_timeout_is_a_full_json_refusal_without_traceback(monkeypatch, capsys) -> None:
    import io

    from atm_bd import cron

    refusal = cron.sync_timeout_from_env({"ATM_BD_CRON_SYNC_TIMEOUT_SECONDS": "soon"})
    assert isinstance(refusal, Refusal)
    monkeypatch.setattr(
        cron.sys,
        "stdin",
        io.StringIO('{"hook":"cron.tick","phase":"lite","caller":{"identity":"lead"}}'),
    )

    cron.main(lambda *_: pytest.fail("a bad timeout must refuse before deciding"), refusal)

    output = capsys.readouterr()
    assert (
        output.out
        == json.dumps(
            {
                "result": "refused",
                "message": (
                    "PHASE_CONFIG_INVALID: cause=ATM_BD_CRON_SYNC_TIMEOUT_SECONDS must be a positive number of "
                    "seconds, got 'soon' Set ATM_BD_CRON_SYNC_TIMEOUT_SECONDS to a positive number of seconds, "
                    "then retry."
                ),
            }
        )
        + "\n"
    )
    assert output.err == ""


@pytest.mark.parametrize(
    ("sync_report", "rows"),
    [
        ({"deferred": True}, []),
        (
            {"deferred": False},
            [{"bead": {"id": "tst-root", "status": "open", "priority": 2}, "blocked": None}],
        ),
    ],
)
def test_tick_skips_decisions_and_acknowledgements_when_snapshot_is_not_fresh(
    monkeypatch, tmp_path: Path, sync_report, rows
) -> None:
    from atm_bd import cron_execute

    events = []

    def list_rows(phase):
        return {"rows": rows, "outage": None}

    cache = SimpleNamespace(
        sync=lambda phase, timeout: events.append(("sync", phase, timeout)) or sync_report,
        list=list_rows,
        close=lambda: events.append(("close",)),
    )
    item = {"seq": 11, "bead": "dev", "last_error": "pending"}
    store = SimpleNamespace(
        drain=lambda: events.append(("drain",)) or [item],
        cache=cache,
    )
    monkeypatch.setattr(cron_collect, "collect", lambda *_: pytest.fail("must not collect stale facts"))
    monkeypatch.setattr(cron, "_ack_escalations", lambda *_: pytest.fail("must not acknowledge escalations"))
    monkeypatch.setattr(
        cron_execute,
        "acknowledge_outputs",
        lambda *_: pytest.fail("must not acknowledge output from a deferred tick"),
    )
    phase_file = SimpleNamespace(key=lambda _: "team", phase_lead="lead")

    reply = cron._tick(
        "lite",
        tmp_path,
        store,
        phase_file,
        lambda *_: pytest.fail("must not decide from a deferred sync"),
        sync_timeout_seconds=9.5,
    )

    assert reply == {
        "result": "pass-through",
        "cron-output": [
            {
                "kind": "message",
                "body": "cache sync deferred after 9.5s; no decisions this tick; next tick retries",
            }
        ],
    }
    assert events == [("drain",), ("sync", "lite", 9.5), ("close",)]


def test_missing_team_is_a_typed_configuration_error(tmp_path: Path) -> None:
    store = SimpleNamespace(list=lambda _: [])
    with pytest.raises(CronFailure) as caught:
        cron_collect.collect("lite", SimpleNamespace(key=lambda _: None), store, tmp_path)
    assert caught.value.refusal.id == ErrorId.PHASE_CONFIG_INVALID
    assert "Set team in the phase file, then retry." in str(caught.value)


def test_failed_action_reply_matches_atm_cron_tick_contract(monkeypatch, tmp_path: Path) -> None:
    from atm_bd import cron_execute

    monkeypatch.setattr(cron, "journal_tick", lambda *_: cron.JournalTickResult([], False))
    monkeypatch.setattr(cron_collect, "collect", lambda *_: "facts")
    monkeypatch.setattr(cron_collect, "load_params", lambda *_: "params")
    refusal = Refusal(ErrorId.ATM_UNAVAILABLE, reason="failed")
    monkeypatch.setattr(
        cron_execute, "execute", lambda *_: [SimpleNamespace(refusal=refusal, output=None, kind="FAILED")]
    )
    store = SimpleNamespace(cache=SimpleNamespace(close=lambda: None))
    phase_file = SimpleNamespace(key=lambda _: "team", phase_lead="lead")
    reply = cron._tick("lite", tmp_path, store, phase_file, lambda *_: [])
    assert reply == {
        "result": "pass-through",
        "cron-output": [
            {
                "kind": "error",
                "body": "ATM_UNAVAILABLE: ATM is unavailable (failed). Check that the ATM CLI and daemon are available, then retry.",
            }
        ],
    }
    # atm-core parse_cron_tick_reply accepts exactly these keys and nonempty output bodies.
    assert set(reply) == {"result", "cron-output"}
    assert all(
        set(item) == {"kind", "body"} and item["kind"] == "error" and item["body"] for item in reply["cron-output"]
    )


def test_escalation_becomes_output_and_is_acknowledged_after_assembly(monkeypatch, tmp_path: Path) -> None:
    from atm_bd import cron_execute

    events = []
    item = {"seq": 1, "bead": "one", "last_error": "BD_CACHE.PRECONDITION: raced"}
    store = SimpleNamespace(
        drain=lambda: [item],
        cache=SimpleNamespace(
            sync=lambda *_: {"deferred": False},
            list=lambda _: {"rows": [], "outage": None},
            close=lambda: None,
        ),
    )
    monkeypatch.setattr(cron_collect, "collect", lambda *_: "facts")
    monkeypatch.setattr(cron_collect, "load_params", lambda *_: "params")
    monkeypatch.setattr(cron_execute, "execute", lambda actions, *_: events.append(("assign", actions)) or [])
    monkeypatch.setattr(cron, "_ack_escalations", lambda _phase, items: events.append(("ack", items)))
    phase_file = SimpleNamespace(key=lambda _: "team", phase_lead="lead")
    reply = cron._tick("lite", tmp_path, store, phase_file, lambda *_: ["assignment"])
    assert reply == {
        "result": "pass-through",
        "cron-output": [{"kind": "error", "body": "[cache] (one) BEAD_RACED: BD_CACHE.PRECONDITION: raced"}],
    }
    assert [event[0] for event in events] == ["assign", "ack"]


def test_lead_reports_and_escalations_use_exact_cron_output(monkeypatch, tmp_path: Path) -> None:
    from atm_bd_types import Report

    monkeypatch.setenv("ATM_IDENTITY", "lead")
    item = {"seq": 7, "bead": "dev", "last_error": "BD_CACHE.PRECONDITION: changed"}
    escalations = iter([cron.JournalTickResult([item], False), cron.JournalTickResult([], False)])
    monkeypatch.setattr(cron, "journal_tick", lambda *_: next(escalations))
    monkeypatch.setattr(cron_collect, "collect", lambda *_: "facts")
    monkeypatch.setattr(cron_collect, "load_params", lambda *_: "params")
    acks = []
    monkeypatch.setattr(cron, "_ack_escalations", lambda _phase, entries: acks.append(entries))
    phase_file = SimpleNamespace(key=lambda _: "team", phase_lead="lead")
    actions = [Report("regular", "info", None, "ready")]

    def tick():
        store = SimpleNamespace(cache=SimpleNamespace(close=lambda: None))
        return cron._tick("lite", tmp_path, store, phase_file, lambda *_: actions.copy())

    first = tick()
    assert first == {
        "result": "pass-through",
        "cron-output": [
            {"kind": "error", "body": "[cache] (dev) BEAD_RACED: BD_CACHE.PRECONDITION: changed"},
            {"kind": "message", "body": "[info] ready"},
        ],
    }
    assert "cron-output" not in tick()  # a report already output is not repeated
    assert acks == [[item], []]


def test_a_bad_stack_bead_leaves_the_tick_running_with_no_stack(monkeypatch, tmp_path: Path) -> None:
    from atm_bd_types import Stage

    bead = SimpleNamespace(id="stack", stage=Stage.STACK)
    store = SimpleNamespace(list=lambda _: [bead])
    phase_file = SimpleNamespace(key=lambda key: "team" if key == "team" else None)  # no integration_branch
    monkeypatch.setattr(cron_collect, "collect_tasks", lambda *_: [])
    monkeypatch.setattr(cron_collect, "stack_of", lambda _: object())
    monkeypatch.setattr(cron_collect, "PhaseFacts", lambda *a, **kw: SimpleNamespace(**kw))
    facts = cron_collect.collect("lite", phase_file, store, tmp_path)
    assert facts.stack is None and facts.top_checks is None


def test_every_team_task_counts_with_or_without_a_bead_and_an_unknown_state_is_not_open(monkeypatch, tmp_path):
    from atm_bd_types import TaskFact, TaskState

    rows = [
        {"task_id": "b1", "assignee": "dev", "state": "active", "team": "team"},
        {"task_id": "side-job", "assignee": "dev", "state": "assigned", "team": "team"},
        {"task_id": "old", "assignee": "dev", "state": "cancelled", "team": "team"},
        {"task_id": "b2", "assignee": "dev", "state": "active", "team": "other-team"},
    ]
    monkeypatch.setattr(cron_collect, "_command", lambda *_: json.dumps(rows))
    beads = [SimpleNamespace(id="b1"), SimpleNamespace(id="b2")]
    assert cron_collect.collect_tasks(tmp_path, beads, "team") == [
        TaskFact("b1", "dev", TaskState.ACTIVE, "b1"),
        TaskFact("side-job", "dev", TaskState.ASSIGNED, None),
        TaskFact("old", "dev", TaskState.COMPLETE, None),
    ]
