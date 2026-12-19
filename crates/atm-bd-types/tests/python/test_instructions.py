"""Deterministic role instruction resolution from controlled phase and roster state."""

import io
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
from atm_bd import cli, instructions

pytestmark = pytest.mark.records("REQ-ABD-0043")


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


def profile_roles(tmp_path, monkeypatch, **roles):
    """Install a controlled atm-bd-lite package whose roles.toml [roles] registers `roles`; return role -> path."""
    root = tmp_path / "installed-package" / "assets"
    for role, relative in roles.items():
        (root / relative).parent.mkdir(parents=True, exist_ok=True)
        (root / relative).write_text(f"{role} directive")
    (root / "roles.toml").write_text("[roles]\n" + "".join(f'{role} = "{path}"\n' for role, path in roles.items()))
    monkeypatch.setattr(instructions.plugins, "registry", lambda: {"atm-bd-lite": root})
    return {role: (root / relative).resolve() for role, relative in roles.items()}


def lite_qa_file():
    import atm_bd_lite

    return (Path(atm_bd_lite.__file__).parent / "assets/roles/quality-mgr.atm-bd.md").resolve()


QA = "Read .claude/agents/quality-mgr.md for your directive"
DEV = "Read .claude/agents/dev.md for your directive"


def test_qa_without_phase_prints_quality_mgr_directive_only(tmp_path, monkeypatch, capsys):
    setup_repo(tmp_path, monkeypatch, [config("one")], set(), {"alice": "qa"})
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.stdin", io.StringIO('{"session_id": "s-1"}'))
    assert cli.main(["instructions", "--harness", "claude", "--identity", "alice"]) == 0
    captured = capsys.readouterr()
    assert captured.out == f"session=s-1 team=test-team identity=alice\n{QA}\n"
    assert captured.err == ""


def test_qa_with_lite_phase_reads_the_installed_lite_package_role_file(tmp_path, monkeypatch):
    setup_repo(tmp_path, monkeypatch, [config("p1")], {"p1"}, {"alice": "qa"})
    assert instructions.resolve(tmp_path, "claude", "alice") == [
        QA,
        f"atm-bd-lite active on phase p1; read {lite_qa_file()}",
    ]


def test_multiple_active_phases_add_one_line_each_after_the_directive(tmp_path, monkeypatch, capsys):
    setup_repo(
        tmp_path,
        monkeypatch,
        [config("second"), config("first"), config("stopped")],
        {"first", "second"},
        {"alice": "qa"},
    )
    qa = profile_roles(tmp_path, monkeypatch, qa="roles/qa.md")["qa"]
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    monkeypatch.chdir(tmp_path)
    assert cli.main(["instructions", "--harness", "codex", "--identity", "alice"]) == 0
    assert capsys.readouterr().out.splitlines()[1:] == [
        "Read .codex/agents/quality-mgr.md for your directive",
        f"atm-bd-lite active on phase first; read {qa}",
        f"atm-bd-lite active on phase second; read {qa}",
    ]


def test_phase_lead_gets_its_roster_role_and_phase_lead_lines(tmp_path, monkeypatch):
    setup_repo(tmp_path, monkeypatch, [config("p1", lead="alice")], {"p1"}, {"alice": "dev"})
    files = profile_roles(tmp_path, monkeypatch, dev="roles/dev.md", **{"phase-lead": "roles/lead.md"})
    assert instructions.resolve(tmp_path, "claude", "alice@test-team") == [
        DEV,
        f"atm-bd-lite active on phase p1; read {files['dev']}",
        f"atm-bd-lite active on phase p1; read {files['phase-lead']}",
    ]


def test_profile_only_role_gets_its_registered_file(tmp_path, monkeypatch):
    setup_repo(tmp_path, monkeypatch, [config("p1")], {"p1"}, {"alice": "publisher"})
    files = profile_roles(tmp_path, monkeypatch, publisher="extra/publisher.md")
    assert instructions.resolve(tmp_path, "claude", "alice") == [
        "Read .claude/agents/publisher.md for your directive",
        f"atm-bd-lite active on phase p1; read {files['publisher']}",
    ]


@pytest.mark.parametrize("active", [set(), {"one"}])
def test_role_the_profile_does_not_register_gets_the_directive_only(tmp_path, monkeypatch, active):
    setup_repo(tmp_path, monkeypatch, [config("one")], active, {"alice": "sanity"})
    monkeypatch.setenv("ATM_IDENTITY", "alice")
    assert instructions.resolve(tmp_path, "claude") == ["Read .claude/agents/sanity.md for your directive"]


def test_unknown_identity_prints_one_stderr_line_and_no_directive(tmp_path, monkeypatch, capsys):
    setup_repo(tmp_path, monkeypatch, [config("one")], {"one"})
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.stdin", io.StringIO('{"session_id": "s-0043"}'))
    assert cli.main(["instructions", "--harness", "claude", "--identity", "outsider"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "session=s-0043 team=test-team identity=outsider\n"
    assert not any(line.startswith("Read .") for line in captured.out.splitlines())
    assert captured.err == (
        "REQUEST_INVALID: field=identity outsider is not in the ATM roster. "
        "Choose a member from `atm members --team test-team --json` and retry with `--identity` set to that member.\n"
    )


@pytest.mark.parametrize("harness", ["claude", "codex"])
def test_claude_and_codex_share_the_session_line_and_differ_in_the_directive(tmp_path, monkeypatch, capsys, harness):
    setup_repo(tmp_path, monkeypatch, [], set(), {"dev": "qa"})
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.stdin", io.StringIO('{"session_id":"s-0043"}'))
    assert cli.main(["instructions", "--harness", harness, "--identity", "dev@atm-bd"]) == 0
    assert capsys.readouterr().out == (
        f"session=s-0043 team=atm-bd identity=dev@atm-bd\nRead .{harness}/agents/quality-mgr.md for your directive\n"
    )


def test_repo_without_atm_bd_directory_still_gets_the_directive(tmp_path, monkeypatch):
    monkeypatch.setattr(instructions.atm, "read_team_roles", lambda *_args, **_kwargs: {"alice": "qa"})
    assert not (tmp_path / ".atm-bd").exists()
    assert instructions.resolve(tmp_path, "claude", "alice") == [QA]


def test_hook_input_without_a_session_id_names_it_unavailable(tmp_path, monkeypatch, capsys):
    setup_repo(tmp_path, monkeypatch, [], set(), {"alice": "dev"})
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.stdin", io.StringIO("not json"))
    assert cli.main(["instructions", "--harness", "claude", "--identity", "alice"]) == 0
    assert capsys.readouterr().out == f"session=unavailable team=test-team identity=alice\n{DEV}\n"


def test_real_phase_file_and_registration_rows(tmp_path, monkeypatch):
    import subprocess

    phase_dir = tmp_path / ".atm-bd"
    phase_dir.mkdir()
    root = Path(__file__).resolve().parents[4]
    fixture = root / "plugins/atm-bd-lite/tests/fixtures/phase-lite.toml"
    (phase_dir / "phase-lite.toml").write_text(fixture.read_text())
    monkeypatch.setattr(
        instructions.atm,
        "_run",
        lambda args, team, phase, cwd, **kwargs: subprocess.CompletedProcess(
            args, 0, '[{"phase":"lite","team":"test-team","active":true}]', ""
        ),
    )
    monkeypatch.setattr(instructions.atm, "read_team_roles", lambda team, phase, cwd, **kwargs: {"alice": "qa"})
    assert instructions.resolve(tmp_path, "claude", "alice") == [
        QA,
        f"atm-bd-lite active on phase lite; read {lite_qa_file()}",
    ]


def test_cron_registration_alone_marks_phase_active(tmp_path, monkeypatch):
    setup_repo(tmp_path, monkeypatch, [config("one")], set(), {"alice": "qa"})
    monkeypatch.setattr(
        instructions.atm,
        "_rows",
        lambda kind, name, team, repo, **kwargs: [{"phase": name, "team": team, "active": kind == "cron"}],
    )
    assert instructions.resolve(tmp_path, "claude", "alice") == [
        QA,
        f"atm-bd-lite active on phase one; read {lite_qa_file()}",
    ]


def test_phase_lead_of_a_profile_that_is_not_installed_gets_the_directive_only(tmp_path, monkeypatch, capsys):
    setup_repo(tmp_path, monkeypatch, [config("one", lead="alice", profile="other")], {"one"}, {"alice": "dev"})
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    monkeypatch.chdir(tmp_path)
    assert cli.main(["instructions", "--harness", "claude", "--identity", "alice"]) == 0
    captured = capsys.readouterr()
    assert captured.out.splitlines()[1:] == [DEV]
    assert captured.err == ""


@pytest.mark.parametrize("ambient", [None, "not-a-member"])
def test_explicit_member_identity_is_used_for_registration_queries(tmp_path, monkeypatch, ambient):
    setup_repo(tmp_path, monkeypatch, [config("one")], {"one"}, {"alice": "qa"})
    if ambient is None:
        monkeypatch.delenv("ATM_IDENTITY", raising=False)
    else:
        monkeypatch.setenv("ATM_IDENTITY", ambient)
    calls = []

    def rows(kind, name, team, repo, *, identity):
        calls.append(identity)
        return [{"phase": name, "team": team, "active": True}]

    monkeypatch.setattr(instructions.atm, "_rows", rows)
    assert instructions.resolve(tmp_path, "claude", "alice") == [
        QA,
        f"atm-bd-lite active on phase one; read {lite_qa_file()}",
    ]
    assert calls == ["alice", "alice"]


def roster_by_phase(monkeypatch, everywhere, phase_team):
    """The ambient roster (phase "") holds `everywhere`; a phase team's roster holds `phase_team`."""
    monkeypatch.setattr(
        instructions.atm,
        "read_team_roles",
        lambda team, phase, cwd, **kwargs: everywhere if phase == "" else phase_team,
    )


def test_nonmember_of_the_phase_team_has_actionable_refusal_without_registration_query(tmp_path, monkeypatch):
    setup_repo(tmp_path, monkeypatch, [config("one")], {"one"})
    roster_by_phase(monkeypatch, {"outsider": "dev"}, {"lead": "dev"})
    monkeypatch.delenv("ATM_IDENTITY", raising=False)

    def unexpected(*args, **kwargs):
        pytest.fail("registration query must not run for a nonmember")

    monkeypatch.setattr(instructions.atm, "_rows", unexpected)
    with pytest.raises(instructions.InstructionsFailure) as caught:
        instructions.resolve(tmp_path, "claude", "outsider")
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
    assert instructions.resolve(tmp_path, "claude", identity) == [
        QA,
        f"atm-bd-lite active on phase good; read {lite_qa_file()}",
    ]
    assert "deleted-team" not in calls


def test_unknown_qualified_identity_names_exact_team_on_stderr(tmp_path, monkeypatch, capsys):
    setup_repo(tmp_path, monkeypatch, [], set())
    assert instructions.resolve(tmp_path, "claude", "outsider@other-team") == []
    assert capsys.readouterr().err == (
        "REQUEST_INVALID: field=identity outsider@other-team is not in the ATM roster. "
        "Choose a member from `atm members --team other-team --json` and retry with `--identity` set to that member.\n"
    )


def test_unknown_identity_without_team_uses_unqualified_members_command(tmp_path, monkeypatch, capsys):
    setup_repo(tmp_path, monkeypatch, [], set())
    monkeypatch.delenv("ATM_TEAM")
    assert instructions.resolve(tmp_path, "claude", "outsider") == []
    assert capsys.readouterr().err == (
        "REQUEST_INVALID: field=identity outsider is not in the ATM roster. "
        "Choose a member from `atm members --json` and retry with `--identity` set to that member.\n"
    )


def test_unknown_ambient_team_refuses_unavailable_phase_roster(tmp_path, monkeypatch):
    from atm_bd_types import ErrorId, Refusal

    setup_repo(tmp_path, monkeypatch, [config("one")], {"one"}, {"alice": "qa"})
    monkeypatch.delenv("ATM_TEAM")
    roster_by_phase(monkeypatch, {"alice": "qa"}, Refusal(ErrorId.ATM_UNAVAILABLE))
    with pytest.raises(instructions.InstructionsFailure) as caught:
        instructions.resolve(tmp_path, "claude", "alice")
    assert str(caught.value) == ("REQUEST_INVALID: field=roster Run `atm members --team test-team --json` and retry.")


def test_unknown_ambient_team_refuses_nonmember_for_phase(tmp_path, monkeypatch):
    setup_repo(tmp_path, monkeypatch, [config("one")], {"one"})
    roster_by_phase(monkeypatch, {"outsider": "dev"}, {"lead": "dev"})
    monkeypatch.delenv("ATM_TEAM")
    with pytest.raises(instructions.InstructionsFailure) as caught:
        instructions.resolve(tmp_path, "claude", "outsider")
    assert str(caught.value) == (
        "REQUEST_INVALID: field=caller outsider is not a member of team test-team. "
        "Choose a member from `atm members --team test-team --json` and retry with `--identity` set to that member."
    )


def test_no_phase_roster_failure_has_full_team_remedy(tmp_path, monkeypatch):
    from atm_bd_types import ErrorId, Refusal

    setup_repo(tmp_path, monkeypatch, [], set())
    monkeypatch.setattr(instructions.atm, "read_team_roles", lambda *_args, **_kw: Refusal(ErrorId.ATM_UNAVAILABLE))
    with pytest.raises(instructions.InstructionsFailure) as caught:
        instructions.resolve(tmp_path, "claude", "alice@test-team")
    assert str(caught.value) == "REQUEST_INVALID: field=roster Check `atm members --team test-team --json` and retry."


def test_real_loader_skips_other_teams_legacy_phase_before_full_validation(tmp_path, monkeypatch):
    directory = tmp_path / ".atm-bd"
    directory.mkdir()
    (directory / "phase-stale.toml").write_text('phase = "stale"\nteam = "deleted-team"\n')
    fixture = Path(__file__).resolve().parents[4] / "plugins/atm-bd-lite/tests/fixtures/phase-lite.toml"
    (directory / "phase-lite.toml").write_text(fixture.read_text())
    monkeypatch.setattr(instructions.atm, "read_team_roles", lambda team, *_args, **_kw: {"alice": "qa"})
    monkeypatch.setattr(
        instructions.atm, "_rows", lambda kind, name, team, repo, **_kw: [{"phase": name, "team": team, "active": True}]
    )
    assert instructions.resolve(tmp_path, "claude", "alice@test-team") == [
        QA,
        f"atm-bd-lite active on phase lite; read {lite_qa_file()}",
    ]


def test_no_phase_or_team_roster_failure_has_full_remedy(tmp_path, monkeypatch):
    from atm_bd_types import ErrorId, Refusal

    setup_repo(tmp_path, monkeypatch, [], set())
    monkeypatch.delenv("ATM_TEAM")
    monkeypatch.setattr(instructions.atm, "read_team_roles", lambda *_args, **_kw: Refusal(ErrorId.ATM_UNAVAILABLE))
    with pytest.raises(instructions.InstructionsFailure) as caught:
        instructions.resolve(tmp_path, "claude", "alice")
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
        assert instructions.resolve(tmp_path, "claude", "alice") == [DEV]
        return
    with pytest.raises(instructions.InstructionsFailure) as caught:
        instructions.resolve(tmp_path, "claude", "alice")
    assert 'delete [[hooks]] and [[cron]], set profile = "<name>"' in str(caught.value)
    assert str(directory / "phase-past.toml") in str(caught.value)
