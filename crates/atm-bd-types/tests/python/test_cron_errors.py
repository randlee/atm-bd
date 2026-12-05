"""Cron preserves actionable, typed failures at its external boundaries."""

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
    monkeypatch.setattr(cron, "journal_tick", lambda *_: None)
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


def test_tick_reports_ci_failure_with_remedy(monkeypatch, tmp_path: Path) -> None:
    from atm_bd import cron_execute

    error = Refusal(ErrorId.GIT_UNAVAILABLE, reason="provider offline")
    sent = []
    monkeypatch.setattr(cron, "journal_tick", lambda *_: None)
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


def test_unavailable_atm_escalation_is_typed(monkeypatch, tmp_path: Path) -> None:
    from atm_bd.cron import _report_escalation, journal_tick

    phase_dir = tmp_path / ".atm-bd"
    phase_dir.mkdir()
    (phase_dir / "phase-lite.toml").write_text('team = "team"\nphase-lead = "lead"\n')
    monkeypatch.setattr("atm_bd.cron.subprocess.run", lambda *_a, **_kw: (_ for _ in ()).throw(OSError("missing atm")))
    item = {"seq": 1, "bead": "one", "last_error": "problem"}
    store = SimpleNamespace(drain=lambda: [item], cache=SimpleNamespace(sync=lambda *_: None))
    refusal = journal_tick("lite", store, lambda row: _report_escalation(tmp_path, "lite", row))
    assert refusal.id == ErrorId.ATM_UNAVAILABLE
    assert (
        "ATM is unavailable (journal escalation report failed). Check that the ATM CLI and daemon are available, then retry."
        in start_failure(refusal).message()
    )


def test_missing_team_is_a_typed_configuration_error(tmp_path: Path) -> None:
    store = SimpleNamespace(list=lambda _: [])
    with pytest.raises(CronFailure) as caught:
        cron_collect.collect("lite", SimpleNamespace(key=lambda _: None), store, tmp_path)
    assert caught.value.refusal.id == ErrorId.PHASE_CONFIG_INVALID
    assert "Set team in the phase file, then retry." in str(caught.value)


def test_failed_action_reply_matches_atm_cron_tick_contract(monkeypatch, tmp_path: Path) -> None:
    from atm_bd import cron_execute

    monkeypatch.setattr(cron, "journal_tick", lambda *_: None)
    monkeypatch.setattr(cron_collect, "collect", lambda *_: ("facts", None))
    monkeypatch.setattr(cron_collect, "load_params", lambda *_: "params")
    monkeypatch.setattr("atm_bd.atm.read_team_roles", lambda *_: {"lead": "lead"})
    refusal = Refusal(ErrorId.ATM_UNAVAILABLE, reason="failed")
    monkeypatch.setattr(cron_execute, "execute", lambda *_: [SimpleNamespace(refusal=refusal)])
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


def test_failed_escalation_does_not_block_assign_and_is_retried(monkeypatch, tmp_path: Path) -> None:
    from atm_bd import cron_execute

    phase_dir = tmp_path / ".atm-bd"
    phase_dir.mkdir()
    (phase_dir / "phase-lite.toml").write_text('team = "team"\nphase-lead = "lead"\n')
    events = []
    item = {"seq": 1, "bead": "one", "last_error": "raced"}
    store = SimpleNamespace(
        drain=lambda: [item],
        cache=SimpleNamespace(sync=lambda *_: None, close=lambda: None),
        mark_announced=lambda seq: events.append(("marked", seq)),
    )
    monkeypatch.setattr(cron_collect, "collect", lambda *_: ("facts", None))
    monkeypatch.setattr(cron_collect, "load_params", lambda *_: "params")
    monkeypatch.setattr("atm_bd.atm.read_team_roles", lambda *_: {"lead": "lead"})
    monkeypatch.setattr(cron_execute, "execute", lambda actions, *_: events.append(("assign", actions)) or [])

    def send(args, **kwargs):
        events.append(("send", args, kwargs["env"].get("ATM_IDENTITY")))
        return SimpleNamespace(returncode=3)

    monkeypatch.setattr("atm_bd.cron.subprocess.run", send)
    phase_file = SimpleNamespace(key=lambda _: "team", phase_lead="lead")
    monkeypatch.setenv("ATM_IDENTITY", "caller")
    for _ in range(2):
        reply = cron._tick("lite", tmp_path, store, phase_file, lambda *_: ["assignment"])
        assert reply["result"] == "pass-through"
        assert reply["cron-output"][0]["kind"] == "error"
    assert [event[0] for event in events] == ["send", "assign", "send", "assign"]
    assert all(event[2] == "caller" and "--as" not in event[1] for event in events if event[0] == "send")
