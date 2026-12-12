import json
import os
import shutil
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[1] / "scripts"
ENTRIES = {
    "atm-bd-cron.py": "atm-bd-cron-impl.py",
    "atm-bd-task-assign-hook.py": "atm-bd-task-assign-hook-impl.py",
    "atm-bd-task-start-hook.py": "atm-bd-task-start-hook-impl.py",
    "atm-bd-task-hook.py": "atm-bd-task-hook-impl.py",
}


@pytest.mark.parametrize("entry", ENTRIES)
@pytest.mark.parametrize("failure", ["missing_import", "handler", "version"])
def test_entry_failure_returns_typed_refusal_and_logs(tmp_path, entry, failure):
    scripts = tmp_path / ".claude/skills/atm-bd-lite/scripts"
    shutil.copytree(SOURCE, scripts)
    expected = version("atm-bd")
    (scripts.parent / "SKILL.md").write_text(
        f"---\nversion: {expected if failure != 'version' else '99.0.0'}\n---\n"
    )
    (tmp_path / ".atm-bd").mkdir()
    (tmp_path / ".atm-bd/python").write_text(sys.executable)
    fake = tmp_path / "fake"
    fake.mkdir()
    if failure == "missing_import":
        (fake / "atm_bd").mkdir()
        (fake / "atm_bd/__init__.py").write_text("")
        (fake / "atm_bd/cron_collect.py").write_text("")
        (fake / "atm_bd_types.py").write_text("")
    elif failure == "handler":
        (scripts / ENTRIES[entry]).write_text(
            'raise RuntimeError("controlled handler failure")\n'
        )
    env = {**os.environ, "HOME": str(tmp_path), "PYTHONPATH": str(fake)}
    result = subprocess.run(
        [sys.executable, str(scripts / entry)],
        cwd=tmp_path,
        env=env,
        input='{"hook":"cron.tick"}',
        text=True,
        capture_output=True,
        check=False,
    )
    reply = json.loads(result.stdout)
    assert result.returncode == 0 and reply["result"] == "refused"
    code = "ATM_BD_VERSION_MISMATCH" if failure == "version" else "PHASE_CONFIG_INVALID"
    assert code in reply["message"] and "atm-bd install atm-bd-lite" in reply["message"]
    assert code in result.stderr and "Traceback" not in result.stderr
    if failure == "version":
        assert "99.0.0" in reply["message"] and expected in reply["message"]
    if failure == "handler":
        assert "controlled handler failure" in reply["message"]


def test_failed_cron_stop_preserves_schedule(tmp_path):
    scripts = tmp_path / ".claude/skills/atm-bd-lite/scripts"
    shutil.copytree(SOURCE, scripts)
    (scripts.parent / "SKILL.md").write_text("---\nversion: 99.0.0\n---\n")
    (tmp_path / ".atm-bd").mkdir()
    (tmp_path / ".atm-bd/python").write_text(sys.executable)
    result = subprocess.run(
        [sys.executable, str(scripts / "atm-bd-cron.py")],
        cwd=tmp_path,
        input='{"hook":"cron.stop"}',
        text=True,
        capture_output=True,
        check=False,
    )
    reply = json.loads(result.stdout)
    assert result.returncode == 0 and reply["stop"] is False
    assert "ATM_BD_VERSION_MISMATCH" in reply["cron-output"][0]["body"]


@pytest.mark.parametrize("entry", ENTRIES)
def test_missing_bootstrap_returns_refusal(tmp_path, entry):
    script = tmp_path / entry
    script.write_bytes((SOURCE / entry).read_bytes())
    result = subprocess.run(
        [sys.executable, str(script)],
        cwd=tmp_path,
        input="{}",
        text=True,
        capture_output=True,
        check=False,
    )
    reply = json.loads(result.stdout)
    assert result.returncode == 0 and reply["result"] == "refused"
    assert (
        "PHASE_CONFIG_INVALID" in reply["message"]
        and "atm-bd install atm-bd-lite" in reply["message"]
    )
    assert "PHASE_CONFIG_INVALID" in result.stderr and "Traceback" not in result.stderr


def test_next_tick_after_failure_is_executed(tmp_path):
    scripts = tmp_path / ".claude/skills/atm-bd-lite/scripts"
    shutil.copytree(SOURCE, scripts)
    (scripts.parent / "SKILL.md").write_text(
        f"---\nversion: {version('atm-bd')}\n---\n"
    )
    (tmp_path / ".atm-bd").mkdir()
    (tmp_path / ".atm-bd/python").write_text(sys.executable)
    impl = scripts / ENTRIES["atm-bd-cron.py"]
    impl.write_text('raise RuntimeError("controlled failure")\n')

    def run():
        return subprocess.run(
            [sys.executable, str(scripts / "atm-bd-cron.py")],
            cwd=tmp_path,
            input='{"hook":"cron.tick"}',
            text=True,
            capture_output=True,
            check=False,
        )

    assert json.loads(run().stdout)["result"] == "refused"
    impl.write_text('print(\'{"result":"pass-through"}\')\n')
    result = run()
    assert (
        result.returncode == 0 and json.loads(result.stdout)["result"] == "pass-through"
    )


@pytest.mark.parametrize("entry", ENTRIES)
def test_doctor_request_returns_shared_doctor_reply(tmp_path, entry):
    scripts = tmp_path / ".claude/skills/atm-bd-lite/scripts"
    shutil.copytree(SOURCE, scripts)
    (scripts.parent / "SKILL.md").write_text(
        f"---\nversion: {version('atm-bd')}\n---\n"
    )
    (tmp_path / ".atm-bd").mkdir()
    (tmp_path / ".atm-bd/python").write_text(sys.executable)
    result = subprocess.run(
        [sys.executable, str(scripts / entry)],
        cwd=tmp_path,
        input='{"hook":"doctor"}',
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0
    assert json.loads(result.stdout) == {
        "success": False,
        "message": "doctor phase must be a single name",
        "findings": [],
    }
