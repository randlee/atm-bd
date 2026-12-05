"""Run Lite assignment blocks against controlled command stubs."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

TEMPLATES = Path(__file__).resolve().parents[1] / "templates"
CASES = [
    ("dev", 0, ["update", "update"]),
    ("dev", 1, ["update", "update"]),
    ("dev", 2, ["update"]),
    ("dev", 3, ["close"]),
    ("qa", 0, ["create", "dep", "create"]),
]
HEAD = "0123456789abcdef0123456789abcdef01234567"


def _block(name: str, index: int) -> str:
    text = (TEMPLATES / f"{name}.xml.j2").read_text(encoding="utf-8")
    blocks = re.findall(r"```bash\n(.*?)\n```", text, re.DOTALL)
    return (
        blocks[index]
        .replace("{{ task_id | string | cdata_escape }}", "task-1")
        .replace("{{ phase | string | cdata_escape }}", "lite")
        .replace("PR='<created pull request number>'", "PR='42'")
    )


def _environment(tmp_path: Path) -> dict[str, str]:
    jq = shutil.which("jq")
    if jq is None:
        pytest.skip("jq is required by the Lite task templates")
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
    print(json.dumps([{"status": "open", "metadata": {"branch": "feature/x", "stack_bead": "stack-1", "sprint_bead": "sprint-1", "phase_bead": "root-1"}}]))
elif name == "bd" and args[:2] == ["show", "stack-1"]:
    print(json.dumps([{"metadata": {"trunk": "main", "layers": [{"branch": "feature/x", "base": "main", "head": "0123456789abcdef0123456789abcdef01234567", "pr": 1}]}}]))
elif name == "bd":
    row = {"op": args[0], "actor": os.environ.get("BEADS_ACTOR"), "identity": os.environ.get("ATM_IDENTITY")}
    if args[0] == "create":
        row.update(id=args[args.index("--id") + 1], created_by=row["actor"], metadata=json.loads(args[args.index("--metadata") + 1]))
    with (root / "writes.jsonl").open("a") as out:
        out.write(json.dumps(row) + "\\n")
elif name == "git" and args[-2:] == ["rev-parse", "HEAD"]:
    print("0123456789abcdef0123456789abcdef01234567")
elif name == "git":
    pass
elif name == "atm":
    sys.stdin.read()
else:
    raise SystemExit(f"unexpected command: {name} {args!r}")
""",
        encoding="utf-8",
    )
    stub.chmod(0o755)
    for name in ("bd", "git", "atm"):
        (bindir / name).symlink_to(stub)
    (tmp_path / ".atm-bd").mkdir()
    (tmp_path / ".atm-bd/phase-lite.toml").write_text('repo = "owner/repo"\n')
    (tmp_path / "task-1-findings.json").write_text(
        json.dumps(
            [
                {"id": "f1", "title": "first", "description": "one", "blocking": True},
                {
                    "id": "f2",
                    "title": "second",
                    "description": "two",
                    "blocking": False,
                },
            ]
        )
    )
    return {
        **os.environ,
        "PATH": f"{bindir}:/usr/bin:/bin",
        "TEST_ROOT": str(tmp_path),
        "TMPDIR": str(tmp_path),
        "ATM_IDENTITY": "dev",
        "BEADS_ACTOR": "stale-machine-actor",
        "META": json.dumps({"layers": []}),
        "TOP": "main",
        "BRANCH": "feature/x",
        "STACK": "stack-1",
        "WORKTREE": str(tmp_path / "worktree"),
    }


@pytest.mark.parametrize(("name", "index", "expected"), CASES)
def test_template_writes_use_atm_identity(
    tmp_path: Path, name: str, index: int, expected: list[str]
) -> None:
    env = _environment(tmp_path)
    result = subprocess.run(
        ["/bin/bash", "-c", _block(name, index)],
        cwd=tmp_path,
        check=False,
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    writes = [
        json.loads(line)
        for line in (tmp_path / "writes.jsonl").read_text().splitlines()
    ]
    assert [write["op"] for write in writes] == expected
    assert all(write["actor"] == write["identity"] == "dev" for write in writes)


@pytest.mark.parametrize(("name", "index", "_expected"), CASES)
@pytest.mark.parametrize("identity", [None, ""])
def test_template_refuses_missing_identity_before_any_write(
    tmp_path: Path, name: str, index: int, _expected, identity
) -> None:
    env = _environment(tmp_path)
    if identity is None:
        env.pop("ATM_IDENTITY")
    else:
        env["ATM_IDENTITY"] = identity
    result = subprocess.run(
        ["/bin/bash", "-c", _block(name, index)],
        cwd=tmp_path,
        check=False,
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert (
        "ATM_IDENTITY must be set to your agent identity before writing beads"
        in result.stderr
    )
    assert not (tmp_path / "writes.jsonl").exists()


def test_findings_use_reviewer_as_created_by_without_reviewer_metadata(
    tmp_path: Path,
) -> None:
    env = _environment(tmp_path)
    findings = [
        {
            "id": "f1",
            "title": "first",
            "description": "one",
            "blocking": True,
            "reviewer": "reviewer",
        },
        {"id": "f2", "title": "second", "description": "two", "blocking": False},
        {
            "id": "f3",
            "title": "third",
            "description": "three",
            "blocking": True,
            "reviewer": "",
        },
    ]
    (tmp_path / "task-1-findings.json").write_text(json.dumps(findings))
    result = subprocess.run(
        ["/bin/bash", "-c", _block("qa", 0)],
        cwd=tmp_path,
        check=False,
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    writes = [
        json.loads(line)
        for line in (tmp_path / "writes.jsonl").read_text().splitlines()
    ]
    creates = [write for write in writes if write["op"] == "create"]
    assert [(row["id"], row["created_by"]) for row in creates] == [
        ("f1", "reviewer"),
        ("f2", "dev"),
        ("f3", "dev"),
    ]
    assert all("reviewer" not in row["metadata"] for row in creates)
    edges = [write for write in writes if write["op"] == "dep"]
    assert len(edges) == 2 and all(row["actor"] == "dev" for row in edges)
