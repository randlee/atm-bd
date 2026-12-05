"""User hook installation and session output with isolated HOME and controlled inputs."""

import json
from pathlib import Path

import pytest
from atm_bd.session_start import install, runner


@pytest.fixture
def hook_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("ATM_HOME", str(tmp_path))
    monkeypatch.delenv("ATM_IDENTITY", raising=False)
    monkeypatch.delenv("ATM_TEAM", raising=False)
    monkeypatch.delenv("TMUX_PANE", raising=False)
    return tmp_path


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n")


def test_install_preserves_other_entries_backs_up_and_is_idempotent(hook_home, capsys):
    claude = hook_home / ".claude/settings.json"
    codex = hook_home / ".codex/hooks.json"
    cursor = hook_home / ".cursor/hooks.json"
    write_json(
        claude,
        {
            "keep": 1,
            "hooks": {
                "SessionStart": [
                    {
                        "matcher": "startup",
                        "hooks": [
                            {"type": "command", "command": "python3 /home/user/.claude/scripts/session-start.py"},
                            {"type": "command", "command": "unrelated"},
                        ],
                    }
                ],
                "Stop": [{"hooks": [{"command": "stop"}]}],
            },
        },
    )
    write_json(
        codex,
        {
            "hooks": {
                "SessionStart": [
                    {
                        "hooks": [
                            {"type": "command", "command": "python3 /home/user/.codex/scripts/session-start.py"},
                        ]
                    }
                ]
            }
        },
    )
    write_json(cursor, {"version": 1, "hooks": {"sessionStart": [{"command": "other-hook"}]}})
    originals = {path: path.read_bytes() for path in (claude, codex, cursor)}
    install.install(hook_home)
    message = capsys.readouterr().out
    assert "Codex:" in message and "trust" in message and "Cursor" in message
    for path, original in originals.items():
        assert path.with_name(path.name + ".bak").read_bytes() == original
    result = json.loads(claude.read_text())
    assert result["keep"] == 1 and result["hooks"]["Stop"] == [{"hooks": [{"command": "stop"}]}]
    assert result["hooks"]["SessionStart"][0]["hooks"] == [{"type": "command", "command": "unrelated"}]
    assert result["hooks"]["SessionStart"][1]["hooks"][0]["command"] == "atm-bd session-start --harness claude"
    assert json.loads(cursor.read_text())["hooks"]["sessionStart"][0] == {"command": "other-hook"}
    after = {path: path.read_bytes() for path in originals}
    install.install(hook_home)
    assert all(path.read_bytes() == content for path, content in after.items())
    assert all(not path.with_name(path.name + ".bak.1").exists() for path in originals)


def test_dry_run_leaves_home_unchanged(hook_home, capsys):
    path = hook_home / ".claude/settings.json"
    write_json(path, {"hooks": {}})
    before = path.read_bytes()
    install.install(hook_home, dry_run=True)
    assert "atm-bd session-start --harness claude" in capsys.readouterr().out
    assert path.read_bytes() == before
    assert not path.with_name(path.name + ".bak").exists()
    assert not (hook_home / ".codex").exists()
    assert not (hook_home / ".cursor").exists()


def test_invalid_later_config_does_not_change_any_file(hook_home):
    path = hook_home / ".claude/settings.json"
    write_json(path, {"hooks": {}})
    before = path.read_bytes()
    invalid = hook_home / ".codex/hooks.json"
    invalid.parent.mkdir()
    invalid.write_text("{invalid")
    with pytest.raises(json.JSONDecodeError):
        install.install(hook_home)
    assert path.read_bytes() == before
    assert not path.with_name(path.name + ".bak").exists()


@pytest.mark.parametrize("harness", ["claude", "codex", "cursor"])
def test_session_start_emits_session_atm_then_pointer_and_extras(hook_home, monkeypatch, harness):
    repo = hook_home / "project"
    repo.mkdir()
    (repo / ".atm-bd").mkdir()
    (repo / ".atm.toml").write_text('[atm]\ndefault_team = "demo"\n')
    monkeypatch.setenv("ATM_IDENTITY", "alice")
    monkeypatch.setattr(runner, "resolve_project_dir", lambda cwd: Path(cwd))
    monkeypatch.setattr(runner.instructions, "resolve", lambda repo, identity: ["Read .atm-bd/base/qa-role.md"])
    monkeypatch.setattr(runner.claude, "build_repo_startup_context", lambda *args: "EXTRA")
    monkeypatch.setattr(runner.codex, "build_repo_startup_context", lambda *args: "EXTRA")
    data = {"session_id": "abc", "source": "startup", "cwd": str(repo)}
    output = runner.run(harness, data)
    context = output["additional_context"] if harness == "cursor" else output["hookSpecificOutput"]["additionalContext"]
    assert context.splitlines()[:4] == [
        "SESSION_ID=abc (starting fresh)",
        "ATM team: demo",
        "ATM identity: alice",
        "Read .atm-bd/base/qa-role.md",
    ]
    assert "EXTRA" in context
    if harness == "cursor":
        assert (repo / ".sc/sessions/cursor/idle-alice.json").is_file()
    elif harness == "codex":
        assert (repo / ".sc/sessions/codex/idle-alice.json").is_file()
    else:
        assert (hook_home / ".claude/mru/project").is_file()


def test_missing_directive_is_silent(hook_home, monkeypatch):
    repo = hook_home / "project"
    repo.mkdir()
    (repo / ".atm-bd").mkdir()
    monkeypatch.setattr(runner, "resolve_project_dir", lambda cwd: Path(cwd))
    monkeypatch.setattr(runner.instructions, "resolve", lambda repo, identity: [])
    output = runner.run("codex", {"session_id": "abc", "source": "compact", "cwd": str(repo)})
    assert output["hookSpecificOutput"]["additionalContext"] == "SESSION_ID=abc (starting fresh)"


@pytest.mark.parametrize("harness", ["claude", "codex", "cursor"])
def test_session_start_preserves_toml_extras_and_tmux_warning(hook_home, monkeypatch, harness):
    repo = hook_home / "project"
    repo.mkdir()
    (repo / ".atm.toml").write_text('[atm]\ndefault_team = "demo"\n[startup.alice]\nall = "existing context"\n')
    monkeypatch.setenv("ATM_IDENTITY", "alice")
    monkeypatch.setattr(runner.claude, "build_tmux_pane_warning", lambda **kwargs: "existing tmux warning")
    monkeypatch.setattr(runner.codex, "build_tmux_pane_warning", lambda **kwargs: "existing tmux warning")
    output = runner.run(harness, {"session_id": "abc", "source": "compact", "cwd": str(repo)})
    context = output["additional_context"] if harness == "cursor" else output["hookSpecificOutput"]["additionalContext"]
    assert "existing context" in context
    assert "existing tmux warning" in context
    if harness == "claude":
        assert "returning from compact" in context
