import json
import os
import shutil
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[1] / "scripts"
from atm_bd_lite import HOOK_SCRIPTS

REGISTERED_ENTRIES = [*HOOK_SCRIPTS.values(), "atm-bd-cron.py"]
ENTRIES = {
    Path(entry).name: f"{Path(entry).stem}-impl.py" for entry in REGISTERED_ENTRIES
}


@pytest.fixture(autouse=True)
def isolated_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv(
        "PYTHONPATH",
        str(tmp_path / "fake")
        + os.pathsep
        + os.pathsep.join(str(p) for p in sys.path if p),
    )


def install_scripts(tmp_path, manifest_version=None):
    scripts = tmp_path / ".claude/skills/atm-bd-lite/scripts"
    shutil.copytree(SOURCE, scripts)
    expected = version("atm-bd")
    version_text = expected if manifest_version is None else manifest_version
    (scripts.parent / "SKILL.md").write_text(f"---\nversion: {version_text}\n---\n")
    helper = tmp_path / ".claude/skills/atm-beads/scripts/profile-python.py"
    helper.parent.mkdir(parents=True)
    source = (
        Path(__file__).resolve().parents[3]
        / "crates/atm-bd-types/python/atm_bd/skills/atm-beads/scripts/profile-python.py"
    )
    shutil.copy2(source, helper)
    environment = tmp_path / ".local/share/atm-bd/venvs" / f"atm-bd-{expected}"
    (environment / "bin").mkdir(parents=True)
    (environment / "bin/python").symlink_to(sys.executable)
    metadata = environment / "lib/python3.11/site-packages/atm_bd-0.dist-info"
    metadata.mkdir(parents=True)
    (metadata / "entry_points.txt").write_text(
        "[atm_bd.plugins]\natm-bd-lite = atm_bd_lite:PhaseProfile\n"
    )
    fake = tmp_path / "fake/atm_bd_lite"
    fake.mkdir(parents=True)
    (fake / "__init__.py").write_text("")
    wheel_scripts = fake / "assets/skills/atm-bd-lite/scripts"
    wheel_scripts.mkdir(parents=True)
    for implementation in ENTRIES.values():
        shutil.copy2(scripts / implementation, wheel_scripts / implementation)
        (scripts / implementation).unlink()
        (scripts / implementation).symlink_to(wheel_scripts / implementation)
    return scripts, expected


@pytest.mark.parametrize("entry", ENTRIES)
@pytest.mark.parametrize("failure", ["missing_import", "handler", "version"])
def test_entry_failure_returns_typed_refusal_and_logs(tmp_path, entry, failure):
    scripts, _expected = install_scripts(
        tmp_path, "99.0.0" if failure == "version" else None
    )
    fake = tmp_path / "fake"
    fake.mkdir(exist_ok=True)
    if failure == "missing_import":
        (fake / "atm_bd").mkdir()
        (fake / "atm_bd/__init__.py").write_text("")
        (fake / "atm_bd/cron_collect.py").write_text("")
        (fake / "atm_bd_types.py").write_text("")
    elif failure == "handler":
        (scripts / ENTRIES[entry]).write_text(
            'raise RuntimeError("controlled handler failure")\n'
        )
    env = {
        **os.environ,
        "HOME": str(tmp_path),
        "PYTHONPATH": str(fake) + os.pathsep + os.environ.get("PYTHONPATH", ""),
    }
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
    code = "PHASE_CONFIG_INVALID"
    assert code in reply["message"] and "atm-bd install atm-bd-lite" in reply["message"]
    assert code in result.stderr and "Traceback" not in result.stderr
    if failure == "version":
        assert "99.0.0" in reply["message"]
    if failure == "handler":
        assert "controlled handler failure" in reply["message"]


def test_failed_cron_stop_preserves_schedule(tmp_path):
    scripts, _ = install_scripts(tmp_path, "99.0.0")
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
    assert "PHASE_CONFIG_INVALID" in reply["cron-output"][0]["body"]


@pytest.mark.parametrize("entry", ENTRIES)
def test_missing_bootstrap_returns_refusal(tmp_path, entry):
    script = tmp_path / entry
    script.write_bytes((SOURCE / entry).read_bytes())
    (tmp_path / "atm_bd_refusal.py").write_bytes(
        (SOURCE / "atm_bd_refusal.py").read_bytes()
    )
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
    scripts, _ = install_scripts(tmp_path)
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
    scripts, _ = install_scripts(tmp_path)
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
        "success": True,
        "message": "ok",
        "findings": [],
    }


@pytest.mark.parametrize(
    ("entry", "allowed"),
    [
        ("atm-bd-task-assign-hook.py", {"TIMEOUT_MS"}),
        ("atm-bd-task-start-hook.py", {"TIMEOUT_MS"}),
        ("atm-bd-task-hook.py", {"TIMEOUT_MS"}),
        ("atm-bd-cron.py", {"CRON_TIMEOUT_MS", "TIMEOUT_MS"}),
    ],
)
def test_launcher_declares_exactly_one_atm_timeout(entry, allowed):
    import ast

    tree = ast.parse((SOURCE / entry).read_text())
    assignments = [
        node
        for node in tree.body
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id in allowed
            for target in node.targets
        )
    ]
    assert len(assignments) == 1
    assert isinstance(assignments[0].value, ast.Constant)
    assert type(assignments[0].value.value) is int and assignments[0].value.value > 0
