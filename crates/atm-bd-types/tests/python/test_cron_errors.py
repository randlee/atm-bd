"""Cron preserves actionable, typed failures at its external boundaries."""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from atm_bd import cron, cron_collect
from atm_bd.cron_errors import CronFailure, start_failure
from atm_bd_types import ErrorId, Refusal


def test_policy_error_keeps_id_and_full_remedy(tmp_path: Path) -> None:
    path = tmp_path / "policy.toml"
    path.write_text("[params]\nwrong = true\n")
    with pytest.raises(CronFailure) as caught:
        cron_collect.load_params(tmp_path)
    assert caught.value.refusal.id == ErrorId.POLICY_BAD_PARAMS
    assert f"Fix {path} so params contains only strings or integers, then retry." in str(caught.value)


def test_phase_failure_and_stop_keep_typed_error(monkeypatch, tmp_path: Path) -> None:
    refusal = Refusal(ErrorId.PHASE_UNREADABLE, path="phase", reason="bad toml")
    monkeypatch.setattr("atm_bd.store.phase.PhaseFilesCli.load", lambda *_: refusal)
    monkeypatch.setitem(sys.modules, "atm_bd.store.cache", SimpleNamespace(CacheStore=object))
    tick = cron.handle_cron({"hook": "cron.tick", "phase": "lite", "caller": {"identity": "lead"}}, tmp_path)
    assert "PHASE_UNREADABLE" in tick["message"]
    assert "Fix the phase file and installed lite profile, then retry." in tick["message"]
    with pytest.raises(CronFailure) as caught:
        cron.handle_cron({"hook": "cron.stop", "phase": "lite", "caller": {"identity": "lead"}}, tmp_path)
    assert caught.value.refusal.id == ErrorId.PHASE_UNREADABLE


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


def test_start_remedy_for_phase_lead_and_atm_failure() -> None:
    lead = Refusal(ErrorId.PHASE_LEAD_NOT_ON_TEAM, agent="lead", team="team", phase="lite")
    message = start_failure(lead).message()
    assert message.count("PHASE_LEAD_NOT_ON_TEAM") == 1
    assert (
        "phase-lead lead is not on team team. Add the agent to that team or set phase-lead to a team member in .atm-bd/phase-lite.toml, then run atm-bd start --phase lite again."
        in message
    )
    atm = start_failure(Refusal(ErrorId.ATM_UNAVAILABLE, reason="send failed")).message()
    assert atm.count("ATM_UNAVAILABLE") == 1
    assert "ATM is unavailable (send failed). Check that the ATM CLI and daemon are available, then retry." in atm


def test_ci_read_error_is_retained(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(cron_collect, "BdCli", lambda *_: SimpleNamespace(phase_tree=lambda _: []))
    monkeypatch.setattr(cron_collect, "collect_tasks", lambda *_: [])
    monkeypatch.setattr(cron_collect, "collect_stack", lambda *_: object())
    monkeypatch.setattr(
        cron_collect, "collect_checks", lambda *_: (_ for _ in ()).throw(ValueError("provider offline"))
    )
    monkeypatch.setattr(cron_collect, "PhaseFacts", lambda *a, **kw: SimpleNamespace(**kw))
    store = SimpleNamespace(list=lambda _: [])
    phase_file = SimpleNamespace(key=lambda _: "team")
    facts, error = cron_collect.collect("lite", phase_file, store, tmp_path)
    assert facts.top_checks is None
    assert error.id == ErrorId.GIT_UNAVAILABLE
    assert "provider offline" in error.message()


def test_tick_refuses_missing_phase_lead_with_roster_remedy(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(cron, "journal_tick", lambda *_: cron.JournalTickResult([], False))
    monkeypatch.setattr(cron_collect, "collect", lambda *_: ("facts", None))
    monkeypatch.setattr(cron_collect, "load_params", lambda *_: "params")
    monkeypatch.setattr("atm_bd.atm.read_team_roles", lambda *_: {"someone": "dev"})
    store = SimpleNamespace(cache=SimpleNamespace(close=lambda: None))
    phase_file = SimpleNamespace(key=lambda _: "team", phase_lead="lead")
    with pytest.raises(CronFailure) as caught:
        cron._tick("lite", tmp_path, store, phase_file, lambda *_: [])
    assert caught.value.refusal.id == ErrorId.PHASE_LEAD_NOT_ON_TEAM
    assert (
        "phase-lead lead is not on team team. Add the agent to that team or set phase-lead to a team member in .atm-bd/phase-lite.toml, then run atm-bd start --phase lite again."
        in str(caught.value)
    )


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


def test_tick_reports_ci_failure_with_remedy(monkeypatch, tmp_path: Path) -> None:
    from atm_bd import cron_execute

    error = Refusal(ErrorId.GIT_UNAVAILABLE, reason="provider offline")
    sent = []
    monkeypatch.setattr(cron, "journal_tick", lambda *_: cron.JournalTickResult([], False))
    monkeypatch.setattr(cron_collect, "collect", lambda *_: ("facts", error))
    monkeypatch.setattr(cron_collect, "load_params", lambda *_: "params")
    monkeypatch.setattr("atm_bd.atm.read_team_roles", lambda *_: {"lead": "lead"})
    monkeypatch.setattr(cron_execute, "execute", lambda actions, *_: sent.extend(actions) or [])
    store = SimpleNamespace(cache=SimpleNamespace(close=lambda: None))
    phase_file = SimpleNamespace(key=lambda _: "team", phase_lead="lead")
    assert cron._tick("lite", tmp_path, store, phase_file, lambda *_: []) == {"result": "pass-through"}
    assert len(sent) == 1
    assert "GIT_UNAVAILABLE" in sent[0].text and "provider offline" in sent[0].text
    assert "Check provider access and pull request checks, then retry." in sent[0].text


def test_missing_team_is_a_typed_configuration_error(tmp_path: Path) -> None:
    store = SimpleNamespace(list=lambda _: [])
    with pytest.raises(CronFailure) as caught:
        cron_collect.collect("lite", SimpleNamespace(key=lambda _: None), store, tmp_path)
    assert caught.value.refusal.id == ErrorId.PHASE_CONFIG_INVALID
    assert "Set team in the phase file, then retry." in str(caught.value)


def test_failed_action_reply_matches_atm_cron_tick_contract(monkeypatch, tmp_path: Path) -> None:
    from atm_bd import cron_execute

    monkeypatch.setattr(cron, "journal_tick", lambda *_: cron.JournalTickResult([], False))
    monkeypatch.setattr(cron_collect, "collect", lambda *_: ("facts", None))
    monkeypatch.setattr(cron_collect, "load_params", lambda *_: "params")
    monkeypatch.setattr("atm_bd.atm.read_team_roles", lambda *_: {"lead": "lead"})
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


def test_missing_caller_is_refused_with_remedy(tmp_path: Path) -> None:
    reply = cron.handle_cron({"hook": "cron.tick", "phase": "lite"}, tmp_path)
    assert reply["result"] == "refused"
    assert "REQUEST_INVALID" in reply["message"]
    assert "Provide caller.identity in the ATM request, then retry." in reply["message"]
    with pytest.raises(CronFailure) as caught:
        cron.handle_cron({"hook": "cron.stop", "phase": "lite"}, tmp_path)
    assert caught.value.refusal.id == ErrorId.REQUEST_INVALID
    assert "Provide caller.identity in the ATM request, then retry." in str(caught.value)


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
    monkeypatch.setattr(
        cron_collect, "collect", lambda *_: (SimpleNamespace(beads=[SimpleNamespace(id="inside")], tasks=[]), None)
    )
    monkeypatch.setattr(cron_collect, "load_params", lambda *_: "params")
    monkeypatch.setattr("atm_bd.atm.read_team_roles", lambda *_: {"lead": "lead"})
    monkeypatch.setattr(cron_execute, "execute", lambda actions, *_: events.append(("assign", actions)) or [])
    monkeypatch.setattr(cron, "_ack_escalations", lambda _phase, items: events.append(("ack", items)))
    monkeypatch.setattr(cron, "_pack_output", lambda items: events.append(("pack", items)) or items)
    phase_file = SimpleNamespace(key=lambda _: "team", phase_lead="lead")
    reply = cron._tick("lite", tmp_path, store, phase_file, lambda *_: ["assignment"])
    assert reply == {
        "result": "pass-through",
        "cron-output": [{"kind": "error", "body": "[cache] (one) BEAD_RACED: BD_CACHE.PRECONDITION: raced"}],
    }
    assert [event[0] for event in events] == ["assign", "pack", "ack"]


def test_cron_output_merges_to_atm_limits_without_losing_unicode() -> None:
    items = [{"kind": "message", "body": f"report {i} é"} for i in range(40)]
    items += [{"kind": "error", "body": "failure" * 12000}]
    packed = cron._pack_output(items)
    assert len(packed) <= 32
    assert all(0 < len(item["body"].encode("utf-8")) <= 65536 for item in packed)
    messages = "".join(item["body"] for item in packed if item["kind"] == "message")
    assert all(item["body"] in messages for item in items[:40])
    errors = "".join(item["body"] for item in packed if item["kind"] == "error")
    assert errors == items[-1]["body"]


def test_lead_reports_and_escalations_use_exact_cron_output(monkeypatch, tmp_path: Path) -> None:
    from atm_bd_types import Report

    monkeypatch.setenv("ATM_IDENTITY", "lead")
    monkeypatch.setattr("atm_bd.cron_execute.subprocess.run", lambda *_a, **_kw: pytest.fail("self-send"))
    item = {"seq": 7, "bead": "dev", "last_error": "BD_CACHE.PRECONDITION: changed"}
    escalations = iter([cron.JournalTickResult([item], False), cron.JournalTickResult([], False)])
    monkeypatch.setattr(cron, "journal_tick", lambda *_: next(escalations))
    monkeypatch.setattr(
        cron_collect, "collect", lambda *_: ("facts", Refusal(ErrorId.GIT_UNAVAILABLE, reason="offline"))
    )
    monkeypatch.setattr(cron_collect, "load_params", lambda *_: "params")
    monkeypatch.setattr("atm_bd.atm.read_team_roles", lambda *_: {"lead": "lead"})
    acks = []
    monkeypatch.setattr(cron, "_ack_escalations", lambda _phase, entries: acks.append(entries))
    phase_file = SimpleNamespace(key=lambda _: "team", phase_lead="lead")
    actions = [
        Report("regular", "info", None, "ready"),
        Report("dispatch-gate:dev:1", "lead", "dev", "Problem: wave-1 blocked due to dirty"),
    ]

    def tick():
        store = SimpleNamespace(cache=SimpleNamespace(close=lambda: None))
        return cron._tick("lite", tmp_path, store, phase_file, lambda *_: actions.copy())

    first = tick()
    assert first == {
        "result": "pass-through",
        "cron-output": [
            {"kind": "error", "body": "[cache] (dev) BEAD_RACED: BD_CACHE.PRECONDITION: changed"},
            {"kind": "message", "body": "[info] ready"},
            {"kind": "error", "body": "[lead] (dev) Problem: wave-1 blocked due to dirty"},
            {
                "kind": "error",
                "body": "[provider] GIT_UNAVAILABLE: reason=offline Check provider access and pull request checks, then retry.",
            },
        ],
    }
    second = tick()
    assert second["cron-output"] == first["cron-output"][2:]
    assert acks == [[item], []]


def test_stack_requires_top_level_integration_branch_with_typed_remedy(monkeypatch, tmp_path: Path) -> None:
    from atm_bd_types import Stage

    bead = SimpleNamespace(id="stack", stage=Stage.STACK)
    store = SimpleNamespace(list=lambda _: [bead])
    phase_file = SimpleNamespace(key=lambda key: {"team": "team", "root": "phase-root"}.get(key))
    monkeypatch.setattr(
        cron_collect, "BdCli", lambda *_: SimpleNamespace(phase_tree=lambda _: [SimpleNamespace(id="stack")])
    )
    monkeypatch.setattr(cron_collect, "_scoped_beads", lambda rows, ids: [row for row in rows if row.id in ids])
    monkeypatch.setattr(cron_collect, "collect_tasks", lambda *_: [])
    monkeypatch.setattr(cron_collect, "stack_of", lambda _: object())
    with pytest.raises(CronFailure) as caught:
        cron_collect.collect("lite", phase_file, store, tmp_path)
    assert caught.value.refusal.id == ErrorId.PHASE_CONFIG_INVALID
    assert "top-level integration_branch is required" in str(caught.value)
    assert "set top-level integration_branch in the phase file, then retry" in str(caught.value)


def test_handled_assign_alternates_report_and_retry(monkeypatch, tmp_path: Path) -> None:
    from atm_bd.cron_execute import PROVIDER_CREATE
    from atm_bd_types import Assign, AssignVars

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("ATM_IDENTITY", "lead")
    monkeypatch.setattr("atm_bd.cron_execute.subprocess.run", lambda *_a, **_kw: pytest.fail("assignment subprocess"))
    item = {"seq": 7, "bead": "dev", "last_error": "BD_CACHE.PRECONDITION: changed"}
    monkeypatch.setattr(cron, "journal_tick", lambda *_: cron.JournalTickResult([item], False))
    monkeypatch.setattr(cron, "_ack_escalations", lambda *_: None)
    monkeypatch.setattr(cron_collect, "collect", lambda *_: ("facts", None))
    monkeypatch.setattr(cron_collect, "load_params", lambda *_: "params")
    monkeypatch.setattr("atm_bd.atm.read_team_roles", lambda *_: {"lead": "lead", "creator": "dev"})
    template = tmp_path / ".claude/skills/atm-bd-lite/templates/dev.xml.j2"
    template.parent.mkdir(parents=True)
    template.write_text("task {{ task_id }}")
    action = Assign("assign:one", "worker", "one", "templates/dev.xml.j2", AssignVars("one", "lite", "lite", None))
    store = SimpleNamespace(cache=SimpleNamespace(close=lambda: None))
    phase_file = SimpleNamespace(key=lambda _: "team", phase_lead="lead")
    reply = cron._tick("lite", tmp_path, store, phase_file, lambda *_: [action])
    assert reply == {
        "result": "handled",
        "atm-action": [
            {
                "command": "task.assign",
                "as": "lead",
                "request": {
                    "home_dir": str(tmp_path),
                    "current_dir": str(tmp_path.resolve()),
                    "caller_identity": "lead",
                    "caller_team": "team",
                    "to": {"agent": "worker"},
                    "message_source": {
                        "Template": {
                            "canonical_template_path": str(template.resolve()),
                            "canonical_template_root": str(template.parent.resolve()),
                            "raw_file_bytes": list(template.read_bytes()),
                            "input_defaults": {},
                            "var_file_values": {
                                "task_id": "one",
                                "phase": "lite",
                                "profile": "lite",
                                "provider": {"create": PROVIDER_CREATE},
                            },
                            "explicit_values": {},
                            "environment_values": {},
                        }
                    },
                    "classification": {"category": None, "tags": [], "content_format": None},
                    "summary_override": None,
                    "requires_ack": False,
                    "task_id": "one",
                    "dry_run": False,
                    "nudge_mode": "deferred",
                },
            }
        ],
        "cron-output": [{"kind": "error", "body": "[cache] (dev) BEAD_RACED: BD_CACHE.PRECONDITION: changed"}],
    }
    second = cron._tick("lite", tmp_path, store, phase_file, lambda *_: [action])
    assert second["result"] == "pass-through"
    assert second["cron-output"] == [
        {"kind": "error", "body": "[cache] (dev) BEAD_RACED: BD_CACHE.PRECONDITION: changed"},
        {
            "kind": "error",
            "body": "Assignment for one is not confirmed: no open ATM task was found. Check the assignee, template, and ATM action errors; retrying on a later tick.",
        },
    ]
    third = cron._tick("lite", tmp_path, store, phase_file, lambda *_: [action])
    assert third["atm-action"] == reply["atm-action"]
    fourth = cron._tick("lite", tmp_path, store, phase_file, lambda *_: [])
    assert fourth["result"] == "pass-through"
    assert all("Assignment for one" not in item["body"] for item in fourth.get("cron-output", []))


def test_assignment_retry_prioritizes_fresh_work_and_alternates():
    from atm_bd_types import Assign, AssignVars

    def action(bead):
        return Assign(f"assign:{bead}", "dev", bead, "task", AssignVars(bead, "lite", "lite", None))

    old, fresh = action("old"), action("fresh")
    report_tick, retries, held, selected = cron._assignment_retry_actions([old, fresh], {"old"}, set(), None)
    assert [item.bead_id for item in report_tick] == ["fresh"]
    assert held == {"old"} and retries == {"old"}
    retry_tick, retries, held, selected = cron._assignment_retry_actions([old, fresh], set(), retries, None)
    assert [item.bead_id for item in retry_tick] == ["fresh", "old"]
    assert not held and retries == {"old"}
    held_again, _, held, _ = cron._assignment_retry_actions([old], {"old"}, retries, selected)
    assert held_again == [] and held == {"old"}


def test_unconfirmed_actions_rotate_until_good_bead_is_assigned(monkeypatch, tmp_path: Path) -> None:
    from atm_bd_types import Assign, AssignVars

    monkeypatch.setenv("ATM_IDENTITY", "lead")
    monkeypatch.setattr(cron, "journal_tick", lambda *_: cron.JournalTickResult([], False))
    monkeypatch.setattr(cron, "_ack_escalations", lambda *_: None)
    monkeypatch.setattr(cron_collect, "collect", lambda *_: (None, None))
    monkeypatch.setattr(cron_collect, "load_params", lambda *_: None)
    monkeypatch.setattr("atm_bd.atm.read_team_roles", lambda *_: {"lead": "lead"})
    template = tmp_path / ".claude/skills/atm-bd-lite/task.j2"
    template.parent.mkdir(parents=True)
    template.write_text("task")
    actions = [
        Assign(f"assign:{bead}", "dev", bead, "task.j2", AssignVars(bead, "lite", "lite", None))
        for bead in ("a-ghost", "z-dev")
    ]
    store = SimpleNamespace(cache=SimpleNamespace(close=lambda: None))
    phase_file = SimpleNamespace(key=lambda _: "team", phase_lead="lead")
    assigned, seen = set(), []
    for _ in range(5):
        reply = cron._tick(
            "lite", tmp_path, store, phase_file, lambda *_: [a for a in actions if a.bead_id not in assigned]
        )
        sent = [item["request"]["task_id"] for item in reply.get("atm-action", [])]
        seen.append(sent)
        if len(seen) == 2:
            assert reply["cron-output"] == [
                {
                    "kind": "error",
                    "body": f"Assignment for {bead} is not confirmed: no open ATM task was found. Check the assignee, template, and ATM action errors; retrying on a later tick.",
                }
                for bead in ("a-ghost", "z-dev")
            ]
        for bead in sent:
            if bead == "a-ghost":
                break  # ATM stops at the first rejected action.
            assigned.add(bead)
    assert seen == [["a-ghost", "z-dev"], [], ["a-ghost"], [], ["z-dev"]]
    assert assigned == {"z-dev"}


def test_completed_task_report_keeps_normal_assignment_rotation(monkeypatch, tmp_path: Path) -> None:
    from atm_bd_types import Assign, AssignVars, TaskFact, TaskState

    monkeypatch.setenv("ATM_IDENTITY", "lead")
    monkeypatch.setattr(cron, "journal_tick", lambda *_: cron.JournalTickResult([], False))
    monkeypatch.setattr(cron, "_ack_escalations", lambda *_: None)
    facts = SimpleNamespace(
        tasks=[TaskFact("land-task", "dev", TaskState.COMPLETE, "land")],
    )
    monkeypatch.setattr(cron_collect, "collect", lambda *_: (facts, None))
    monkeypatch.setattr(cron_collect, "load_params", lambda *_: None)
    monkeypatch.setattr("atm_bd.atm.read_team_roles", lambda *_: {"lead": "lead"})
    action = Assign("assign:land", "dev", "land", "land.j2", AssignVars("land", "lite", "lite", None))
    template = tmp_path / ".claude/skills/atm-bd-lite/land.j2"
    template.parent.mkdir(parents=True)
    template.write_text("task {{ task_id }}")
    state_dir = tmp_path / ".atm-bd/state/phase-lite"
    store = SimpleNamespace(cache=SimpleNamespace(close=lambda: None))
    phase_file = SimpleNamespace(key=lambda _: "team", phase_lead="lead")

    first_assignment = cron._tick("lite", tmp_path, store, phase_file, lambda *_: [action])
    assert first_assignment["result"] == "handled"
    assert first_assignment["atm-action"][0]["request"]["task_id"] == "land"

    held = cron._tick("lite", tmp_path, store, phase_file, lambda *_: [action])
    assert held == {
        "result": "pass-through",
        "cron-output": [{"kind": "message", "body": "land: previous task complete, bead still open; assigning again"}],
    }
    assert not (state_dir / "completed-task-reports.json").exists()

    retry = cron._tick("lite", tmp_path, store, phase_file, lambda *_: [action])
    assert retry["result"] == "handled"
    assert retry["atm-action"][0]["request"]["task_id"] == "land"
    assert "cron-output" not in retry


def test_collect_filters_outside_beads_and_links_before_all_profile_facts(monkeypatch, tmp_path: Path) -> None:
    from atm_bd.beads import PhaseTreeBead
    from atm_bd_types import Stage, Status
    from atm_bd_types._native import _bead

    inside = _bead(
        "inside",
        Status.OPEN,
        Stage.DEV,
        "dev",
        open_blockers=["outside", "inside2"],
        blocks_ids=["outside"],
        checked_bead="outside",
        stack_bead="outside",
        sprint="outside",
    )
    inside2 = _bead("inside2", Status.CLOSED, Stage.DEV, None)
    outside = _bead("outside", Status.OPEN, Stage.STACK, None)
    store = SimpleNamespace(list=lambda _: [inside, outside, inside2])
    tree = [PhaseTreeBead("inside", Status.OPEN, Stage.DEV), PhaseTreeBead("inside2", Status.CLOSED, Stage.DEV)]
    monkeypatch.setattr(cron_collect, "BdCli", lambda *_: SimpleNamespace(phase_tree=lambda _: tree))
    seen = []
    monkeypatch.setattr(
        cron_collect, "collect_tasks", lambda repo, beads, team: seen.extend(bead.id for bead in beads) or []
    )
    monkeypatch.setattr(cron_collect, "collect_checks", lambda *_: None)
    monkeypatch.setattr(cron_collect, "PhaseFacts", lambda *args, **kwargs: SimpleNamespace(**kwargs))
    phase_file = SimpleNamespace(key=lambda key: {"root": "phase-root", "team": "team"}.get(key))
    facts, _ = cron_collect.collect("lite", phase_file, store, tmp_path)
    assert seen == ["inside", "inside2"]
    assert [item.id for item in facts.beads] == ["inside", "inside2"]
    row = facts.beads[0]
    assert row.open_blockers == ["outside", "inside2"] and row.blocks_ids == []
    assert row.checked_bead is None and row.stack_bead is None and row.sprint is None
    assert facts.stack is None


def test_tick_never_executes_profile_actions_for_outside_beads(monkeypatch, tmp_path: Path) -> None:
    from atm_bd import cron_execute
    from atm_bd_types import Assign, AssignVars, Report

    monkeypatch.setattr(cron, "journal_tick", lambda *_: cron.JournalTickResult([], False))
    monkeypatch.setattr(cron, "_ack_escalations", lambda *_: None)
    facts = SimpleNamespace(beads=[SimpleNamespace(id="inside")], tasks=[])
    monkeypatch.setattr(cron_collect, "collect", lambda *_: (facts, None))
    monkeypatch.setattr(cron_collect, "load_params", lambda *_: None)
    monkeypatch.setattr("atm_bd.atm.read_team_roles", lambda *_: {"lead": "lead"})
    sent = []
    monkeypatch.setattr(cron_execute, "execute", lambda actions, *_: sent.extend(actions) or [])
    monkeypatch.setattr(cron_execute, "acknowledge_outputs", lambda *_: None)
    monkeypatch.setattr(cron_execute, "_read_keys", lambda *_: set())
    monkeypatch.setattr(cron_execute, "_write_json", lambda *_: None)
    phase_file = SimpleNamespace(key=lambda _: "team", phase_lead="lead")
    store = SimpleNamespace(cache=SimpleNamespace(close=lambda: None))
    actions = [
        Assign("out", "dev", "outside", "dev.xml", AssignVars("outside", "lite", "lite", None)),
        Report("external", "cache", "outside", "outside report"),
        Report("internal", "cache", "inside", "inside report"),
    ]
    assert cron._tick("lite", tmp_path, store, phase_file, lambda *_: actions) == {"result": "pass-through"}
    assert [action.key for action in sent] == ["internal"]
