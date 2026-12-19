"""REQ-ABL-0014: exercise dev start and worktree behavior with controlled replies."""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

TEMPLATE = Path(__file__).resolve().parents[1] / "templates/dev.xml.j2"


@pytest.mark.records("REQ-ABL-0014")
def test_reassigned_dev_gate_finds_worktree_by_branch(tmp_path):
    """REQ-ABL-0014: only the claimed assignee starts the same ready task."""
    atm = os.environ.get("ATM_TEST_ATM") or shutil.which("atm")
    if not atm:
        pytest.skip("ATM_TEST_ATM or atm on PATH is required")
    home = tmp_path / "home"
    home.mkdir()
    primary = tmp_path / "primary"
    remote = tmp_path / "remote.git"
    subprocess.run(
        ["git", "init", "--bare", "-q", "-b", "main", str(remote)], check=True
    )
    subprocess.run(["git", "init", "-q", "-b", "main", str(primary)], check=True)
    (primary / "tracked.txt").write_text("base\n")
    subprocess.run(["git", "-C", str(primary), "add", "tracked.txt"], check=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(primary),
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.com",
            "commit",
            "-qm",
            "base",
        ],
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(primary), "remote", "add", "origin", str(remote)], check=True
    )
    subprocess.run(
        ["git", "-C", str(primary), "push", "-q", "origin", "main"], check=True
    )
    (primary / ".beads").mkdir()
    binary = tmp_path / "bin"
    binary.mkdir()
    state = tmp_path / "bead.json"
    state.write_text(json.dumps({"status": "open", "assignee": "dev-x"}))
    bd = binary / "bd"
    bd.write_text("""#!/usr/bin/env python3
import json, os, pathlib, sys
args = sys.argv[1:]
if args[0] == "show":
    if args[1] == "task":
        bead = json.loads(pathlib.Path(os.environ["BEAD_STATE"]).read_text())
        print(json.dumps([{"id": "task", **bead, "metadata": {"branch": "sprint/a", "stack_bead": "stack"}, "dependencies": []}]))
    elif args[1] == "stack":
        print(json.dumps([{"metadata": {"layers": [], "trunk": "main"}}]))
    else:
        sys.exit(2)
elif args[0] == "ready":
    assert os.environ["BEADS_DIR"] == os.environ["PRIMARY"] + "/.beads"
    assert pathlib.Path.cwd() == pathlib.Path(os.environ["EXPECTED_WORKTREE"])
    if os.environ.get("EXPECT_FILE"):
        assert pathlib.Path("unfinished.txt").read_text() == "work from X"
    print(json.dumps([{"id": "task"}]))
elif args[0] == "update" and args[1] == "task":
    path = pathlib.Path(os.environ["BEAD_STATE"])
    bead = json.loads(path.read_text())
    if "--claim" in args:
        bead.update(status="in_progress", assignee=os.environ["ATM_IDENTITY"])
    if "--status" in args:
        bead["status"] = args[args.index("--status") + 1]
    if "--assignee" in args:
        bead["assignee"] = args[args.index("--assignee") + 1]
    path.write_text(json.dumps(bead))
elif args[0] != "update":
    sys.exit(2)
""")
    bd.chmod(0o755)
    fake_atm = binary / "atm"
    (primary / "templates").mkdir()
    (primary / "templates/task-start.md.j2").write_text("start")
    fake_atm.write_text(
        """#!/usr/bin/env python3
import json, os, pathlib, sys
args = sys.argv[1:]
received = None
if "--vars" in args and args[args.index("--vars") + 1] == "-":
    received = json.loads(sys.stdin.read())
if args[:2] == ["task", "start"]:
    if os.environ.get("FAIL_START"):
        sys.exit(1)
    template = pathlib.Path(args[args.index("--template") + 1])
    if pathlib.Path.cwd() != pathlib.Path(os.environ["PRIMARY"]) or not template.is_file():
        print("template could not be resolved: No such file or directory", file=sys.stderr)
        sys.exit(1)
with open(os.environ["ATM_LOG"], "a") as log:
    log.write(json.dumps({"args": args, "vars": received}) + "\\n")
"""
    )
    fake_atm.chmod(0o755)
    variables = tmp_path / "vars.json"
    variables.write_text(
        json.dumps(
            {
                "templates": "templates",
                "task_id": "task",
                "phase": "p",
                "profile": "atm-bd-lite",
                "primary": str(
                    primary
                ),  # ADR-ABD-0001: the dispatcher supplies the primary checkout
            }
        )
    )
    rendered = subprocess.run(
        [atm, "compose", "--template", str(TEMPLATE), "--vars", str(variables)],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert "python3 -c" not in rendered
    assert ".metadata.worktree" not in rendered
    assert rendered.count("worktree list --porcelain") == 1
    close_block = re.findall(r"```bash\n(.*?)```", rendered, re.DOTALL)[-1]
    assert 'bd close "$TASK_ID"' in close_block
    assert '(cd "$PRIMARY" && atm task close "$TASK_ID" completed' in close_block
    assert '"$PRIMARY/.atm-bd/phase-$PHASE.toml"' in close_block
    assert '--vars "$CLOSE_VARS"' in close_block
    assert '--vars "$(jq' not in close_block
    gate = re.search(r"```bash\n(.*?)```", rendered, re.DOTALL)
    assert gate is not None
    worktree = home / "work/sprint-a"
    env = {
        **os.environ,
        "HOME": str(home),
        "PATH": f"{binary}:{os.environ['PATH']}",
        "PRIMARY": str(primary),
        "EXPECTED_WORKTREE": str(worktree),
        "ATM_WORKTREE_PATH": str(worktree),
        "ATM_LOG": str(tmp_path / "atm.log"),
        "BEAD_STATE": str(state),
        "ATM_IDENTITY": "dev-x",
        "ATM_TASK_SCRATCH": str(tmp_path / "scratch"),
        "FAIL_START": "1",
    }
    failed_start = subprocess.run(
        ["bash", "-c", gate.group(1)],
        cwd=primary,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert failed_start.returncode != 0
    assert json.loads(state.read_text()) == {"status": "open", "assignee": ""}
    assert not (tmp_path / "atm.log").exists()
    state.write_text(json.dumps({"status": "open", "assignee": "dev-x"}))
    env.pop("FAIL_START")
    first = subprocess.run(
        ["bash", "-c", gate.group(1)],
        cwd=primary,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(state.read_text()) == {
        "status": "in_progress",
        "assignee": "dev-x",
    }, first.stderr
    assert (tmp_path / "scratch/task-worktree").read_text().strip() == str(worktree)
    (worktree / "unfinished.txt").write_text("work from X")
    subprocess.run(
        [str(bd), "update", "task", "--status", "open", "--assignee", ""],
        cwd=primary,
        env=env,
        check=True,
    )
    subprocess.run(
        [str(fake_atm), "task", "close", "task", "cancelled"],
        cwd=primary,
        env=env,
        check=True,
    )
    assert json.loads(state.read_text()) == {"status": "open", "assignee": ""}
    env.update(
        ATM_IDENTITY="dev-y",
        EXPECT_FILE="1",
        ATM_WORKTREE_PATH=str(tmp_path / "different-choice"),
    )
    subprocess.run(
        [str(bd), "update", "task", "--assignee", "dev-y"],
        cwd=primary,
        env=env,
        check=True,
    )
    subprocess.run(
        ["bash", "-c", gate.group(1)],
        cwd=worktree,  # ADR-ABD-0001: the rendered primary, not the cwd, names the checkout
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert (worktree / "unfinished.txt").read_text() == "work from X"
    assert json.loads(state.read_text()) == {
        "status": "in_progress",
        "assignee": "dev-y",
    }
    calls = [
        json.loads(line) for line in (tmp_path / "atm.log").read_text().splitlines()
    ]
    starts = [call for call in calls if call["args"][:3] == ["task", "start", "task"]]
    assert len(starts) == 2
    assert [call["vars"] for call in starts] == [
        {"phase": "p", "task_id": "task"},
        {"phase": "p", "task_id": "task"},
    ]
