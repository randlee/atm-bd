"""The lite layer evidence validator checks format only."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

from atm_bd_types import ErrorId, Hook

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "atm-bd-task-hook-impl.py"
HEAD = "0123456789abcdef0123456789abcdef01234567"


def load_profile():
    spec = importlib.util.spec_from_file_location("lite_close_policy", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.LiteProfile()


def test_valid_layer_block_passes_without_comparing_ledger_values() -> None:
    req = SimpleNamespace(
        close_report=f'done\n```json\n{{"layer":2,"base":"feature/x","head":"{HEAD}"}}\n```'
    )
    bead = SimpleNamespace(branch="feature/work")
    assert load_profile().verify_dev_evidence(req, bead) is None


def test_missing_multiple_malformed_and_extra_key_layer_blocks_refuse() -> None:
    profile = load_profile()
    bead = SimpleNamespace(branch="feature/work")
    reports = [
        "no layer evidence",
        (
            f'```json\n{{"layer":1,"base":"main","head":"{HEAD}"}}\n```\n'
            f'```json\n{{"layer":2,"base":"main","head":"{HEAD}"}}\n```'
        ),
        f'```json\n{{"layer":0,"base":"main","head":"{HEAD}"}}\n```',
        f'```json\n{{"layer":1,"base":"main","head":"{HEAD}","extra":true}}\n```',
        '```json\n{"layer":1,"base":"main","head":"ABC"}\n```',
    ]
    for report in reports:
        refusal = profile.verify_dev_evidence(
            SimpleNamespace(close_report=report), bead
        )
        assert refusal is not None
        assert refusal.id == ErrorId.STACK_NOT_RECORDED
        assert refusal.message(Hook.TASK_CLOSE) == (
            "STACK_NOT_RECORDED: feature/work is not on the ledger. Run the stack block in your task, "
            "then close again with one fenced JSON layer block: "
            '{"layer": 1, "base": "main", "head": "0123456789abcdef0123456789abcdef01234567"}.'
        )


def test_dev_template_close_block_submits_required_evidence(tmp_path: Path) -> None:
    import json
    import os
    import re
    import shutil
    import subprocess
    import sys

    import pytest
    from atm_bd_types import HookRequest, Refusal

    jq = shutil.which("jq")
    if jq is None:
        pytest.skip("jq is required by the development task template")
    source = (SCRIPT.parents[1] / "templates/dev.xml.j2").read_text(encoding="utf-8")
    script = source.rsplit("```bash\n", 1)[1].split("\n```", 1)[0]
    script = script.replace("{{ task_id | string | cdata_escape }}", "task-1")
    script = script.replace("{{ phase | string | cdata_escape }}", "lite")
    (tmp_path / ".atm-bd").mkdir()
    (tmp_path / ".atm-bd/phase-lite.toml").write_text('repo = "owner/repo"\n')
    bindir = tmp_path / "bin"
    bindir.mkdir()
    (bindir / "jq").symlink_to(jq)
    stub = bindir / "stub"
    stub.write_text(
        f"#!{sys.executable}\n"
        + """import json, os, pathlib, sys
name = pathlib.Path(sys.argv[0]).name
args = sys.argv[1:]
root = pathlib.Path(os.environ["TEST_ROOT"])
if name == "bd" and args[:2] == ["show", "task-1"]:
    print(json.dumps([{"status": "closed" if (root / "closed").exists() else "in_progress", "metadata": {"branch": "feature/x", "stack_bead": "stack-1"}}]))
elif name == "bd" and args[:2] == ["show", "stack-1"]:
    print(json.dumps([{"metadata": {"layers": [{"branch": "feature/x", "base": 'base/"quoted', "head": "0123456789abcdef0123456789abcdef01234567"}]}}]))
elif name == "git" and args == ["fetch", "https://github.com/owner/repo.git", "feature/x"]:
    with (root / "log").open("a") as out: out.write("fetch\\n")
elif name == "bd" and args == ["close", "task-1", "--reason", "completed"]:
    assert os.environ.get("BEADS_ACTOR") == "dev"
    with (root / "log").open("a") as out: out.write("close-bead\\n")
    (root / "closed").touch()
elif name == "atm" and args == ["task", "close", "task-1", "completed", "--stdin"]:
    with (root / "log").open("a") as out: out.write("close-task\\n")
    (root / "report").write_text(sys.stdin.read())
    if not (root / "attempted").exists():
        (root / "attempted").touch()
        raise SystemExit(1)
else:
    raise SystemExit(f"unexpected command: {name} {args!r}")
""",
        encoding="utf-8",
    )
    stub.chmod(0o755)
    for name in ("bd", "git", "atm"):
        (bindir / name).symlink_to(stub)
    env = {
        **os.environ,
        "PATH": f"{bindir}:/usr/bin:/bin",
        "TEST_ROOT": str(tmp_path),
        "ATM_IDENTITY": "dev",
    }
    first = subprocess.run(
        ["/bin/bash", "-c", script],
        cwd=tmp_path,
        env=env,
        check=False,
        capture_output=True,
        text=True,
    )
    assert first.returncode == 1
    subprocess.run(
        ["/bin/bash", "-c", script],
        cwd=tmp_path,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )
    assert (tmp_path / "log").read_text().splitlines() == [
        "fetch",
        "close-bead",
        "close-task",
        "fetch",
        "close-task",
    ]
    report = (tmp_path / "report").read_text()
    blocks = [
        json.loads(block)
        for block in re.findall(r"```json\n(.*?)\n```", report, re.DOTALL)
    ]
    assert blocks == [
        {"fixed": HEAD},
        {"layer": 1, "base": 'base/"quoted', "head": HEAD},
    ]
    request = {
        "schema_version": "1.0.0",
        "hook": "task.close",
        "team": "team",
        "phase": "lite",
        "caller": {"identity": "dev", "team": "team", "host": None},
        "custom": {},
        "request": {
            "home_dir": str(tmp_path),
            "current_dir": str(tmp_path),
            "caller_identity": "dev",
            "caller_team": "team",
            "to": None,
            "message_source": {"Inline": report},
            "requires_ack": False,
            "task_id": "task-1",
            "task_op": {"op": "close", "outcome": "completed"},
            "dry_run": False,
        },
    }
    parsed = HookRequest.parse(json.dumps(request))
    assert isinstance(parsed, HookRequest)
    assert not isinstance(parsed.fix_evidence(), Refusal)
    assert (
        load_profile().verify_dev_evidence(parsed, SimpleNamespace(branch="feature/x"))
        is None
    )
