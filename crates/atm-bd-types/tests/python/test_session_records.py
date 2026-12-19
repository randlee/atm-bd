"""Session record deduplication preserves each harness's record semantics."""

import json

import pytest
from atm_bd.session_start import claude, codex
from atm_bd.session_start import session_start_shared as shared

pytestmark = pytest.mark.records("REQ-ABD-0036")


@pytest.mark.parametrize("tool", ["claude", "codex", "cursor"])
def test_record_preserves_existing_fields_and_harness_specific_mode(tmp_path, monkeypatch, tool):
    monkeypatch.delenv("SC_LAUNCH_ID", raising=False)
    monkeypatch.delenv("SC_SESSION_RECORD", raising=False)
    for key in ("ATM_TEAM", "ATM_IDENTITY", "TMUX_PANE"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(shared, "iso_now", lambda: "2026-01-02T03:04:05Z")
    monkeypatch.setattr(claude, "find_atm_toml", lambda _: (tmp_path, None))
    monkeypatch.setattr(codex, "find_atm_toml", lambda _: (tmp_path, None))
    directory = tmp_path / ".sc" / "sessions" / tool
    directory.mkdir(parents=True)
    path = directory / "old-session.json"
    original = {
        "native_session_id": "session",
        "started_at": "2025-01-01T00:00:00Z",
        "launch_id": "saved",
        "mode": "review",
        "model": "old-model",
        "agent_type": "dev",
        "description": "old",
        "exit_code": 0,
        "atm_team": "team",
    }
    path.write_text(json.dumps(original))
    data = {"cwd": str(tmp_path), "description": "new", "model": "new-model", "agent_id": "agent"}
    if tool == "claude":
        claude.write_project_session_record(data, "session", "startup")
    else:
        codex.write_project_session_record(data, "session", "startup", tool)
    record = json.loads(path.read_text())
    assert record["launch_id"] == "saved" and record["started_at"] == original["started_at"]
    assert record["updated_at"] == "2026-01-02T03:04:05Z" and record["exit_code"] == 0
    assert record["description"] == "new" and record["atm_team"] == "team"
    assert record["mode"] == ("interactive" if tool == "claude" else "review")
    if tool == "claude":
        assert record["agent_id"] == "agent" and record["agent_type"] == "dev" and "model" not in record
    else:
        assert record["model"] == "new-model" and "agent_id" not in record


def test_override_rejects_paths_outside_session_directory(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("SC_LAUNCH_ID", "launch")
    monkeypatch.setenv("SC_SESSION_RECORD", str(tmp_path / "outside.json"))
    assert claude.resolve_session_record_override(tmp_path) == (None, None)
    assert codex.resolve_session_record_override(tmp_path) == (None, None)
    errors = capsys.readouterr().err
    assert "[atm-hook]" in errors and "[codex-hook]" in errors
