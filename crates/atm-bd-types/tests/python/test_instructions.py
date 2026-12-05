"""Deterministic role instruction resolution from controlled phase and roster state."""

from types import SimpleNamespace

import pytest
from atm_bd import cli, instructions


def config(name, lead="lead", package="atm_bd_lite", team="test-team"):
    return SimpleNamespace(
        phase=name,
        phase_lead=lead,
        team=team,
        plugin=SimpleNamespace(profile=SimpleNamespace(package=package)),
    )


def setup_repo(repo, monkeypatch, configs, active, roles=None):
    directory = repo / ".atm-bd"
    directory.mkdir()
    (directory / "installed.toml").write_text(
        '[atm-bd.plugins.atm-bd-lite.roles]\nqa = "roles/qa.md"\nphase-lead = "roles/lead.md"\n'
    )
    for item in configs:
        (directory / f"phase-{item.phase}.toml").touch()
    monkeypatch.setattr(instructions.phase, "load", lambda repo, name: next(c for c in configs if c.phase == name))
    monkeypatch.setattr(
        instructions.atm,
        "_rows",
        lambda kind, name, team, repo, **kwargs: [{"phase": name, "team": team, "active": name in active}],
    )
    monkeypatch.setattr(
        instructions.atm, "read_team_roles", lambda team, phase, cwd, **kwargs: {"lead": "dev", **(roles or {})}
    )


def role_file(repo, relative, text="private directive"):
    path = repo / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def test_multiple_active_phases_print_pointers_only(tmp_path, monkeypatch, capsys):
    setup_repo(
        tmp_path,
        monkeypatch,
        [config("second"), config("first"), config("stopped")],
        {"first", "second"},
        {"alice": "qa"},
    )
    role_file(tmp_path, ".atm-bd-lite/qa/qa-role.md")
    monkeypatch.chdir(tmp_path)
    assert cli.main(["instructions", "--identity", "alice"]) == 0
    assert capsys.readouterr().out == (
        "atm-bd-lite phase-first in progress. Read .atm-bd-lite/qa/qa-role.md for your directive\n"
        "atm-bd-lite phase-second in progress. Read .atm-bd-lite/qa/qa-role.md for your directive\n"
    )


def test_phase_lead_overrides_roster(tmp_path, monkeypatch):
    setup_repo(tmp_path, monkeypatch, [config("one", lead="alice")], {"one"}, {"alice": "dev"})
    role_file(tmp_path, ".atm-bd-lite/phase-lead/phase-lead-role.md")
    assert instructions.resolve(tmp_path, "alice@test-team") == [
        "atm-bd-lite phase-one in progress. Read .atm-bd-lite/phase-lead/phase-lead-role.md for your directive"
    ]


@pytest.mark.parametrize("active", [set(), {"one"}])
def test_fallback_when_no_active_phase_or_no_plugin_role(tmp_path, monkeypatch, active):
    setup_repo(tmp_path, monkeypatch, [config("one")], active, {"alice": "dev"})
    role_file(tmp_path, ".atm-bd/base/dev-role.md")
    monkeypatch.setenv("ATM_IDENTITY", "alice")
    assert instructions.resolve(tmp_path) == ["Read .atm-bd/base/dev-role.md for your directive"]


def test_unknown_role_is_typed_actionable_refusal(tmp_path, monkeypatch):
    setup_repo(tmp_path, monkeypatch, [], set(), {"alice": "unknown"})
    with pytest.raises(instructions.InstructionsFailure) as caught:
        instructions.resolve(tmp_path, "alice")
    assert caught.value.refusal.id == instructions.ErrorId.REQUEST_INVALID
    assert str(caught.value) == (
        "REQUEST_INVALID: field=role Assign alice a known agent_type in the ATM roster and retry."
    )


def test_missing_plugin_role_is_typed_actionable_refusal(tmp_path, monkeypatch):
    setup_repo(tmp_path, monkeypatch, [config("one")], {"one"}, {"alice": "qa"})
    with pytest.raises(instructions.InstructionsFailure) as caught:
        instructions.resolve(tmp_path, "alice")
    assert caught.value.refusal.id == instructions.ErrorId.REQUEST_INVALID
    assert str(caught.value) == (
        "REQUEST_INVALID: field=role file Restore .atm-bd-lite/qa/qa-role.md "
        f"by running `atm-bd install atm-bd-lite --repo {tmp_path.resolve()}` and retry."
    )


def test_real_phase_file_and_registration_rows(tmp_path, monkeypatch):
    import subprocess
    from pathlib import Path

    phase_dir = tmp_path / ".atm-bd"
    phase_dir.mkdir()
    root = Path(__file__).resolve().parents[4]
    fixture = root / "plugins/atm-bd-lite/tests/fixtures/phase-lite.toml"
    (phase_dir / "phase-lite.toml").write_text(fixture.read_text())
    (phase_dir / "installed.toml").write_text('[atm-bd.plugins.atm-bd-lite.roles]\nqa = "roles/qa.md"\n')
    role_file(tmp_path, ".atm-bd-lite/qa/qa-role.md")
    monkeypatch.setattr(
        instructions.atm,
        "_run",
        lambda args, team, phase, cwd, **kwargs: subprocess.CompletedProcess(
            args, 0, '[{"phase":"lite","team":"test-team","active":true}]', ""
        ),
    )
    monkeypatch.setattr(instructions.atm, "read_team_roles", lambda team, phase, cwd, **kwargs: {"alice": "qa"})
    assert instructions.resolve(tmp_path, "alice") == [
        "atm-bd-lite phase-lite in progress. Read .atm-bd-lite/qa/qa-role.md for your directive"
    ]


def test_cron_registration_alone_marks_phase_active(tmp_path, monkeypatch):
    setup_repo(tmp_path, monkeypatch, [config("one")], set(), {"alice": "qa"})
    monkeypatch.setattr(
        instructions.atm,
        "_rows",
        lambda kind, name, team, repo, **kwargs: [{"phase": name, "team": team, "active": kind == "cron"}],
    )
    role_file(tmp_path, ".atm-bd-lite/qa/qa-role.md")
    assert instructions.resolve(tmp_path, "alice") == [
        "atm-bd-lite phase-one in progress. Read .atm-bd-lite/qa/qa-role.md for your directive"
    ]


def test_cli_missing_base_role_fails_without_partial_output(tmp_path, monkeypatch, capsys):
    setup_repo(tmp_path, monkeypatch, [], set(), {"alice": "publisher"})
    monkeypatch.chdir(tmp_path)
    assert cli.main(["instructions", "--identity", "alice"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == (
        "REQUEST_INVALID: field=role file Restore .atm-bd/base/publisher-role.md "
        f"by running `atm-bd install atm-bd-lite --repo {tmp_path.resolve()}` and retry.\n"
    )


@pytest.mark.parametrize("ambient", [None, "not-a-member"])
def test_explicit_member_identity_is_used_for_registration_queries(tmp_path, monkeypatch, ambient):
    setup_repo(tmp_path, monkeypatch, [config("one")], {"one"}, {"alice": "qa"})
    role_file(tmp_path, ".atm-bd-lite/qa/qa-role.md")
    if ambient is None:
        monkeypatch.delenv("ATM_IDENTITY", raising=False)
    else:
        monkeypatch.setenv("ATM_IDENTITY", ambient)
    calls = []

    def rows(kind, name, team, repo, *, identity):
        calls.append(identity)
        return [{"phase": name, "team": team, "active": True}]

    monkeypatch.setattr(instructions.atm, "_rows", rows)
    assert instructions.resolve(tmp_path, "alice") == [
        "atm-bd-lite phase-one in progress. Read .atm-bd-lite/qa/qa-role.md for your directive"
    ]
    assert calls == ["alice", "alice"]


def test_nonmember_caller_has_actionable_refusal_without_registration_query(tmp_path, monkeypatch):
    setup_repo(tmp_path, monkeypatch, [config("one")], {"one"})
    monkeypatch.delenv("ATM_IDENTITY", raising=False)

    def unexpected(*args, **kwargs):
        pytest.fail("registration query must not run for a nonmember")

    monkeypatch.setattr(instructions.atm, "_rows", unexpected)
    with pytest.raises(instructions.InstructionsFailure) as caught:
        instructions.resolve(tmp_path, "outsider")
    assert str(caught.value) == (
        "REQUEST_INVALID: field=caller outsider is not a member of team test-team. "
        "Choose a member from `atm members --team test-team --json` and retry with `--identity` set to that member."
    )


def test_atm_commands_receive_explicit_identity_at_subprocess_boundary(tmp_path, monkeypatch):
    import json
    import subprocess

    calls = []

    def run(args, **kwargs):
        calls.append((args, kwargs["env"]["ATM_IDENTITY"]))
        data = {"members": [{"name": "alice", "agent_type": "qa"}]} if args[1] == "members" else []
        return subprocess.CompletedProcess(args, 0, json.dumps(data), "")

    monkeypatch.setenv("ATM_IDENTITY", "outsider")
    monkeypatch.setattr(instructions.atm, "run_command", run)
    assert instructions.atm.read_team_roles("test-team", "one", tmp_path, identity="alice") == {"alice": "qa"}
    assert instructions.atm._rows("hook", "one", "test-team", tmp_path, identity="alice") == []
    assert [identity for _, identity in calls] == ["alice", "alice"]
