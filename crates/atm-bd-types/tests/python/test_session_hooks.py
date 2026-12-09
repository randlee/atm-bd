"""User hook installation and session output with isolated HOME and controlled inputs."""

import json
import shlex
import subprocess
import sys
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
    monkeypatch.setattr(install, "_validate", lambda harness, command: None)
    monkeypatch.setattr(install, "_refuse_interpreter", lambda executable: None)  # tests run from this checkout's .venv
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
                            {"type": "command", "command": "other-start"},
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
    assert f"+++ {claude}" in message and f"+++ {cursor}" in message  # the diff of each changed file
    assert "Codex:" in message and "trust" in message and "Cursor" in message
    for path in (claude, cursor):
        assert path.with_name(path.name + ".bak").read_bytes() == originals[path]
    assert codex.read_bytes() == originals[codex] and not codex.with_name("hooks.json.bak").exists()  # global script
    result = json.loads(claude.read_text())
    assert result["keep"] == 1 and result["hooks"]["Stop"] == [{"hooks": [{"command": "stop"}]}]
    assert result["hooks"]["SessionStart"][0]["hooks"] == [  # other entries are kept
        {"type": "command", "command": "other-start"},
        {"type": "command", "command": "unrelated"},
    ]
    assert shlex.split(result["hooks"]["SessionStart"][1]["hooks"][0]["command"]) == [
        str(Path(sys.executable).absolute()),
        "-m",
        "atm_bd",
        "session-start",
        "--harness",
        "claude",
    ]
    assert json.loads(cursor.read_text())["hooks"]["sessionStart"][0] == {"command": "other-hook"}
    after = {path: path.read_bytes() for path in originals}
    capsys.readouterr()
    install.install(hook_home)
    assert "+++" not in capsys.readouterr().out
    assert all(path.read_bytes() == content for path, content in after.items())
    assert all(not path.with_name(path.name + ".bak.1").exists() for path in originals)


def test_dry_run_leaves_home_unchanged(hook_home, capsys):
    path = hook_home / ".claude/settings.json"
    write_json(path, {"hooks": {}})
    before = path.read_bytes()
    install.install(hook_home, dry_run=True)
    assert "-m atm_bd session-start --harness claude" in capsys.readouterr().out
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
    with pytest.raises(ValueError, match=r"Invalid JSON in .*\.codex/hooks\.json.*rerun atm-bd install"):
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


def test_failed_command_validation_refuses_before_any_change(hook_home, monkeypatch):
    path = hook_home / ".claude/settings.json"
    write_json(path, {"hooks": {"SessionStart": [{"hooks": [{"command": "other-start"}]}]}})
    before = path.read_bytes()
    calls = []

    def fail(harness, command):
        calls.append((harness, command))
        raise ValueError("REQUEST_INVALID: field=session hook command Reinstall atm-bd and retry.")

    monkeypatch.setattr(install, "_validate", fail)
    with pytest.raises(ValueError, match="REQUEST_INVALID: field=session hook command"):
        install.install(hook_home)
    assert calls == [("claude", install._command("claude"))]
    assert path.read_bytes() == before
    assert not path.with_name(path.name + ".bak").exists()
    assert not (hook_home / ".codex").exists()


def test_validator_runs_exact_command_with_isolated_event(monkeypatch):
    calls = []

    def command(args, **kwargs):
        calls.append((args, kwargs))
        assert json.loads(kwargs["input"])["session_id"] == "atm-bd-hook-check"
        assert kwargs["env"]["HOME"] == kwargs["cwd"]
        assert "ATM_IDENTITY" not in kwargs["env"]
        return subprocess.CompletedProcess(
            args, 0, '{"hookSpecificOutput":{"additionalContext":"SESSION_ID=atm-bd-hook-check"}}', ""
        )

    monkeypatch.setenv("ATM_IDENTITY", "alice")
    monkeypatch.setattr(install.subprocess, "run", command)
    expected = install._command("claude")
    install._validate("claude", expected)
    assert calls[0][0] == expected
    assert install._owned(shlex.join(expected), "claude")


def test_cursor_workspace_roots_resolves_context_and_record(hook_home, monkeypatch):
    repo = hook_home / "workspace"
    repo.mkdir()
    (repo / ".atm.toml").write_text('[atm]\ndefault_team = "demo"\n[startup.alice]\nall = "workspace extra"\n')
    (repo / ".atm-bd").mkdir()
    monkeypatch.setenv("ATM_IDENTITY", "alice")
    monkeypatch.setattr(runner, "resolve_project_dir", lambda cwd: Path(cwd))
    monkeypatch.setattr(runner.instructions, "resolve", lambda repo, identity: [f"pointer for {repo.name}"])
    result = runner.run("cursor", {"session_id": "abc", "source": "startup", "workspace_roots": [str(repo)]})
    context = result["additional_context"]
    assert "ATM team: demo" in context and "workspace extra" in context and "pointer for workspace" in context
    assert (repo / ".sc/sessions/cursor/idle-alice.json").is_file()
    assert list((repo / ".sc/sessions/cursor").glob("*-abc.json"))


@pytest.mark.parametrize("harness", ["claude", "codex", "cursor"])
def test_failure_is_fail_open_with_session_atm_and_warning(hook_home, monkeypatch, harness):
    repo = hook_home / "workspace"
    repo.mkdir()
    (repo / ".atm.toml").write_text('[atm]\ndefault_team = "demo"\n')
    monkeypatch.setenv("ATM_IDENTITY", "alice")

    def fail(*args, **kwargs):
        raise PermissionError("cannot write session record")

    if harness == "claude":
        monkeypatch.setattr(runner.claude, "main", fail)
    else:
        monkeypatch.setattr(runner.codex, "write_idle_marker", fail)
    data = {"session_id": "abc", "source": "startup", "cwd": str(repo)}
    result = runner.run(harness, data)
    context = result["additional_context"] if harness == "cursor" else result["hookSpecificOutput"]["additionalContext"]
    assert context.splitlines() == [
        "SESSION_ID=abc",
        "ATM team: demo",
        "ATM identity: alice",
        "WARNING: session-start failed; some startup context may be missing.",
    ]


def test_validator_failure_is_typed_and_actionable(monkeypatch):
    def fail(args, **kwargs):
        return subprocess.CompletedProcess(args, 2, "", "old version")

    monkeypatch.setattr(install.subprocess, "run", fail)
    command = install._command("codex")
    with pytest.raises(install.HookValidationError) as caught:
        install._validate("codex", command)
    assert caught.value.refusal.id == install.ErrorId.REQUEST_INVALID
    assert str(caught.value) == (
        f"REQUEST_INVALID: field=session hook command Cannot run {shlex.join(command)}: exit 2: old version. "
        "Reinstall atm-bd in this Python environment and retry `atm-bd install-hooks`."
    )


def test_command_preserves_virtualenv_python_symlink(tmp_path, monkeypatch):
    venv = tmp_path / "venv" / "bin"
    venv.mkdir(parents=True)
    executable = venv / "python"
    executable.symlink_to(sys.executable)
    monkeypatch.setattr(install.sys, "executable", str(executable))
    assert install._command("codex")[0] == str(executable)


def _entry(python):
    return {
        "hooks": {
            "SessionStart": [
                {"hooks": [{"type": "command", "command": f"{python} -m atm_bd session-start --harness claude"}]}
            ]
        }
    }


def test_entry_on_another_existing_interpreter_is_refused_unless_forced(hook_home, tmp_path):
    other = tmp_path / "other-python"
    other.write_text("")
    path = hook_home / ".claude/settings.json"
    write_json(path, _entry(other))
    before = path.read_bytes()
    with pytest.raises(ValueError) as error:
        install.install(hook_home)
    assert str(error.value) == (
        f"REQUEST_INVALID: field=session hook interpreter. {path} runs {other}. "
        "Run `atm-bd install-hooks --force` to point it here."
    )
    assert path.read_bytes() == before and not (hook_home / ".codex").exists()
    install.install(hook_home, force=True)
    command = json.loads(path.read_text())["hooks"]["SessionStart"][0]["hooks"][0]["command"]
    assert shlex.split(command)[0] == str(Path(sys.executable).absolute())


def test_entry_on_a_missing_interpreter_is_replaced_in_place(hook_home, tmp_path):
    path = hook_home / ".claude/settings.json"
    document = _entry(tmp_path / "gone" / "python")
    document["hooks"]["SessionStart"].append({"hooks": [{"type": "command", "command": "after"}]})
    write_json(path, document)
    install.install(hook_home)
    entries = json.loads(path.read_text())["hooks"]["SessionStart"]
    assert shlex.split(entries[0]["hooks"][0]["command"])[0] == str(Path(sys.executable).absolute())
    assert entries[1:] == [{"hooks": [{"type": "command", "command": "after"}]}]  # order kept


def test_this_installs_launcher_form_is_the_same_install(hook_home):
    path = hook_home / ".claude/settings.json"
    launcher = Path(sys.executable).absolute().parent / "atm-bd"
    write_json(
        path,
        {
            "hooks": {
                "SessionStart": [
                    {"hooks": [{"type": "command", "command": f"{launcher} session-start --harness claude"}]}
                ]
            }
        },
    )
    install.install(hook_home)  # no --force: the launcher sits in this interpreter's own bin directory
    command = json.loads(path.read_text())["hooks"]["SessionStart"][0]["hooks"][0]["command"]
    assert shlex.split(command)[0] == str(Path(sys.executable).absolute())


def test_the_files_own_indent_is_kept(hook_home):
    path = hook_home / ".claude/settings.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"keep": 1, "hooks": {}}, indent=4) + "\n")
    install.install(hook_home)
    assert path.read_text().startswith('{\n    "keep": 1,\n    "hooks": {')


def test_files_holding_the_global_session_start_scripts_are_byte_unchanged(hook_home):
    claude, codex = hook_home / ".claude/settings.json", hook_home / ".codex/hooks.json"
    for path, harness in ((claude, "claude"), (codex, "codex")):
        script = f"python3 {hook_home}/.{harness}/scripts/session-start.py"
        write_json(path, {"hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": script}]}]}})
    before = claude.read_bytes(), codex.read_bytes()

    install.install(hook_home)

    assert (claude.read_bytes(), codex.read_bytes()) == before
    assert (hook_home / ".cursor/hooks.json").exists()


@pytest.mark.parametrize(("place", "named"), [("tmp/venv", "a temp directory"), ("repo/.venv", "a git checkout")])
def test_interpreter_in_a_temp_dir_or_a_repo_venv_is_refused(tmp_path, monkeypatch, place, named):
    home, python = tmp_path / "home", tmp_path / place / "bin/python"  # tmp_path is under the temp directory
    (tmp_path / "repo/.git").mkdir(parents=True)
    python.parent.mkdir(parents=True)
    monkeypatch.setattr(install.sys, "executable", str(python))
    monkeypatch.setenv("HOME", str(home))

    with pytest.raises(ValueError, match=f"REQUEST_INVALID.*is in {named}. ") as refused:
        install.install(home)
    assert str(refused.value).endswith("Run `uv tool install atm-bd`, then `~/.local/bin/atm-bd install-hooks`.")
    assert not home.exists()


def test_a_dotfiles_git_at_or_above_home_is_not_a_checkout(tmp_path, monkeypatch):
    home = tmp_path / "home"
    (home / ".git").mkdir(parents=True)  # dotfiles repo in HOME
    (tmp_path / ".git").mkdir()  # and one above HOME
    python = home / ".local/share/uv/tools/atm-bd/bin/python"
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setattr(install, "TEMP_DIRS", ())  # tmp_path itself is under the temp directory
    monkeypatch.setattr(install.tempfile, "gettempdir", lambda: str(tmp_path / "elsewhere"))

    install._refuse_interpreter(str(python))

    (home / ".local/.git").mkdir(parents=True)  # the first .git below HOME is a checkout
    with pytest.raises(ValueError, match="is in a git checkout"):
        install._refuse_interpreter(str(python))
