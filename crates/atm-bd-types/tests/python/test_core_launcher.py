"""The shared launcher uses the interpreter recorded at install time."""

import pytest
from atm_bd import launcher


def test_launcher_executes_core_with_recorded_interpreter(tmp_path, monkeypatch):
    recorded = tmp_path / "python"
    recorded.touch()
    recorded.chmod(0o755)
    (tmp_path / ".atm-bd").mkdir()
    (tmp_path / ".atm-bd" / "python").write_text(str(recorded))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(launcher.sys, "argv", ["launcher.py"])
    called = []
    monkeypatch.setattr(launcher.os, "execv", lambda path, args: called.append((path, args)))
    launcher.launch(True)
    assert called == [(str(recorded), [str(recorded), "-m", "atm_bd.entry"])]


@pytest.mark.parametrize("hook", [True, False])
def test_launcher_reports_missing_interpreter(tmp_path, monkeypatch, capsys, hook):
    monkeypatch.chdir(tmp_path)
    if hook:
        launcher.launch(True)
        assert capsys.readouterr().out == '{"result":"not-applicable"}\n'
    else:
        with pytest.raises(SystemExit) as caught:
            launcher.launch(False)
        assert caught.value.code == 1
        assert "run `atm-bd install`" in capsys.readouterr().err


@pytest.mark.parametrize("name,expected", [("task.close", True), ("cron.tick", False)])
def test_launcher_recognizes_request_kind_on_bootstrap_failure(tmp_path, monkeypatch, capsys, name, expected):
    import io
    import json

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(launcher.sys, "stdin", io.StringIO(json.dumps({"hook": name})))
    if expected:
        launcher.launch()
        assert capsys.readouterr().out == '{"result":"not-applicable"}\n'
    else:
        with pytest.raises(SystemExit):
            launcher.launch()
