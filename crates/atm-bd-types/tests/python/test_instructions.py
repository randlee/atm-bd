"""Deterministic role instruction resolution from controlled phase and roster state."""

from types import SimpleNamespace

import pytest
from atm_bd import cli, instructions


@pytest.fixture(autouse=True)
def default_team(monkeypatch):
    monkeypatch.setenv("ATM_TEAM", "test-team")


def config(name, lead="lead", profile="atm-bd-lite", team="test-team"):
    return SimpleNamespace(
        phase=name,
        phase_lead=lead,
        team=team,
        external_repo=None,
        plugin=SimpleNamespace(profile=profile, settings={}),
    )


def setup_repo(repo, monkeypatch, configs, active, roles=None):
    directory = repo / ".atm-bd"
    directory.mkdir()
    (directory / "installed.toml").write_text(
        '[atm-bd.plugins.atm-bd-lite.roles]\nqa = "roles/qa.md"\nphase-lead = "roles/lead.md"\n'
    )
    for item in configs:
        (directory / f"phase-{item.phase}.toml").write_text(f'phase = "{item.phase}"\nteam = "{item.team}"\n')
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


def test_unknown_identity_is_typed_actionable_refusal(tmp_path, monkeypatch):
    setup_repo(tmp_path, monkeypatch, [], set())
    monkeypatch.setenv("ATM_TEAM", "test-team")
    with pytest.raises(instructions.InstructionsFailure) as caught:
        instructions.resolve(tmp_path, "outsider")
    assert str(caught.value) == (
        "REQUEST_INVALID: field=identity outsider is not in the ATM roster. "
        "Choose a member from `atm members --team test-team --json` and retry with `--identity` set to that member."
    )


def test_missing_plugin_role_is_silent(tmp_path, monkeypatch, capsys):
    setup_repo(tmp_path, monkeypatch, [config("one")], {"one"}, {"alice": "qa"})
    role_file(tmp_path, ".atm-bd/base/qa-role.md")
    monkeypatch.chdir(tmp_path)
    assert cli.main(["instructions", "--identity", "alice"]) == 0
    captured = capsys.readouterr()
    assert captured.out == captured.err == ""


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


@pytest.mark.parametrize("role", ["lead", "dev", "publisher"])
def test_cli_missing_base_role_is_silent(tmp_path, monkeypatch, capsys, role):
    setup_repo(tmp_path, monkeypatch, [], set(), {"alice": role})
    monkeypatch.chdir(tmp_path)
    assert cli.main(["instructions", "--identity", "alice"]) == 0
    captured = capsys.readouterr()
    assert captured.out == captured.err == ""


def test_missing_phase_lead_base_role_is_silent(tmp_path, monkeypatch, capsys):
    setup_repo(tmp_path, monkeypatch, [config("one", lead="alice", profile="other")], {"one"}, {"alice": "dev"})
    monkeypatch.chdir(tmp_path)
    assert cli.main(["instructions", "--identity", "alice"]) == 0
    captured = capsys.readouterr()
    assert captured.out == captured.err == ""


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


@pytest.mark.parametrize("identity,ambient_team", [("alice@test-team", "other-team"), ("alice", "test-team")])
def test_other_teams_stale_phase_never_queries_its_roster(tmp_path, monkeypatch, identity, ambient_team):
    from atm_bd_types import ErrorId, Refusal

    setup_repo(tmp_path, monkeypatch, [config("stale", team="deleted-team"), config("good")], {"good"}, {"alice": "qa"})
    monkeypatch.setenv("ATM_TEAM", ambient_team)
    calls = []

    def roles(team, phase, cwd, **kwargs):
        calls.append(team)
        if team == "deleted-team":
            return Refusal(ErrorId.ATM_UNAVAILABLE, reason="team missing")
        return {"alice": "qa"}

    monkeypatch.setattr(instructions.atm, "read_team_roles", roles)
    role_file(tmp_path, ".atm-bd-lite/qa/qa-role.md")
    assert instructions.resolve(tmp_path, identity) == [
        "atm-bd-lite phase-good in progress. Read .atm-bd-lite/qa/qa-role.md for your directive"
    ]
    assert "deleted-team" not in calls


def test_unknown_qualified_identity_without_phase_names_exact_team(tmp_path, monkeypatch):
    setup_repo(tmp_path, monkeypatch, [], set())
    with pytest.raises(instructions.InstructionsFailure) as caught:
        instructions.resolve(tmp_path, "outsider@other-team")
    assert str(caught.value) == (
        "REQUEST_INVALID: field=identity outsider@other-team is not in the ATM roster. "
        "Choose a member from `atm members --team other-team --json` and retry with `--identity` set to that member."
    )


def test_unknown_identity_without_team_uses_unqualified_members_command(tmp_path, monkeypatch):
    setup_repo(tmp_path, monkeypatch, [], set())
    monkeypatch.delenv("ATM_TEAM")
    with pytest.raises(instructions.InstructionsFailure) as caught:
        instructions.resolve(tmp_path, "outsider")
    assert str(caught.value) == (
        "REQUEST_INVALID: field=identity outsider is not in the ATM roster. "
        "Choose a member from `atm members --json` and retry with `--identity` set to that member."
    )


def test_unknown_ambient_team_refuses_unavailable_phase_roster(tmp_path, monkeypatch):
    from atm_bd_types import ErrorId, Refusal

    setup_repo(tmp_path, monkeypatch, [config("one")], {"one"}, {"alice": "qa"})
    monkeypatch.delenv("ATM_TEAM")
    monkeypatch.setattr(instructions.atm, "read_team_roles", lambda *_args, **_kw: Refusal(ErrorId.ATM_UNAVAILABLE))
    with pytest.raises(instructions.InstructionsFailure) as caught:
        instructions.resolve(tmp_path, "alice")
    assert str(caught.value) == ("REQUEST_INVALID: field=roster Run `atm members --team test-team --json` and retry.")


def test_unknown_ambient_team_refuses_nonmember_for_phase(tmp_path, monkeypatch):
    setup_repo(tmp_path, monkeypatch, [config("one")], {"one"})
    monkeypatch.delenv("ATM_TEAM")
    with pytest.raises(instructions.InstructionsFailure) as caught:
        instructions.resolve(tmp_path, "outsider")
    assert str(caught.value) == (
        "REQUEST_INVALID: field=caller outsider is not a member of team test-team. "
        "Choose a member from `atm members --team test-team --json` and retry with `--identity` set to that member."
    )


def test_no_phase_roster_failure_has_full_team_remedy(tmp_path, monkeypatch):
    from atm_bd_types import ErrorId, Refusal

    setup_repo(tmp_path, monkeypatch, [], set())
    monkeypatch.setattr(instructions.atm, "read_team_roles", lambda *_args, **_kw: Refusal(ErrorId.ATM_UNAVAILABLE))
    with pytest.raises(instructions.InstructionsFailure) as caught:
        instructions.resolve(tmp_path, "alice@test-team")
    assert str(caught.value) == "REQUEST_INVALID: field=roster Check `atm members --team test-team --json` and retry."


def test_real_loader_skips_other_teams_legacy_phase_before_full_validation(tmp_path, monkeypatch):
    from pathlib import Path

    directory = tmp_path / ".atm-bd"
    directory.mkdir()
    (directory / "phase-stale.toml").write_text('phase = "stale"\nteam = "deleted-team"\n')
    fixture = Path(__file__).resolve().parents[4] / "plugins/atm-bd-lite/tests/fixtures/phase-lite.toml"
    (directory / "phase-lite.toml").write_text(fixture.read_text())
    (directory / "installed.toml").write_text('[atm-bd.plugins.atm-bd-lite.roles]\nqa = "roles/qa.md"\n')
    role_file(tmp_path, ".atm-bd-lite/qa/qa-role.md")
    monkeypatch.setattr(instructions.atm, "read_team_roles", lambda team, *_args, **_kw: {"alice": "qa"})
    monkeypatch.setattr(
        instructions.atm, "_rows", lambda kind, name, team, repo, **_kw: [{"phase": name, "team": team, "active": True}]
    )
    assert instructions.resolve(tmp_path, "alice@test-team") == [
        "atm-bd-lite phase-lite in progress. Read .atm-bd-lite/qa/qa-role.md for your directive"
    ]


def test_no_phase_or_team_roster_failure_has_full_remedy(tmp_path, monkeypatch):
    from atm_bd_types import ErrorId, Refusal

    setup_repo(tmp_path, monkeypatch, [], set())
    monkeypatch.delenv("ATM_TEAM")
    monkeypatch.setattr(instructions.atm, "read_team_roles", lambda *_args, **_kw: Refusal(ErrorId.ATM_UNAVAILABLE))
    with pytest.raises(instructions.InstructionsFailure) as caught:
        instructions.resolve(tmp_path, "alice")
    assert str(caught.value) == "REQUEST_INVALID: field=roster Check `atm members --json` and retry."


OLD_FORMAT = 'phase = "{name}"\nteam = "test-team"\nphase-lead = "lead"\n[[hooks]]\nname = "task.close"\n[plugin]\nprofile = "x:Y"\n'


@pytest.mark.parametrize("active", [False, True])
def test_old_format_file_of_a_past_phase_is_skipped_and_of_an_active_phase_names_the_remedy(
    tmp_path, monkeypatch, active
):
    directory = tmp_path / ".atm-bd"
    directory.mkdir()
    (directory / "phase-past.toml").write_text(OLD_FORMAT.format(name="past"))
    monkeypatch.setattr(
        instructions.atm, "_rows", lambda *_args, **_kwargs: [{"phase": "past", "team": "test-team", "active": active}]
    )
    monkeypatch.setattr(instructions.atm, "read_team_roles", lambda *_args, **_kwargs: {"alice": "dev"})
    if not active:
        assert instructions.resolve(tmp_path, "alice") == []
        return
    with pytest.raises(instructions.InstructionsFailure) as caught:
        instructions.resolve(tmp_path, "alice")
    assert 'delete [[hooks]] and [[cron]], set profile = "<name>"' in str(caught.value)
    assert str(directory / "phase-past.toml") in str(caught.value)
