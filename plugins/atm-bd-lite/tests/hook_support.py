from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
ASSETS = REPO / "python/atm_bd_lite/assets"
ROOT = ASSETS / "skills/atm-bd-lite"
SCRIPTS = ROOT / "scripts"


def load(name: str):
    spec = importlib.util.spec_from_file_location(
        name.replace("-", "_"), SCRIPTS / name
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def request(
    hook: str,
    *,
    task: str = "t1",
    caller: str = "dev",
    assignee: str | None = None,
    outcome: str = "completed",
    values: dict | None = None,
) -> str:
    return json.dumps(
        {
            "schema_version": "1.0.0",
            "hook": hook,
            "team": "team",
            "phase": "lite",
            "caller": {"identity": caller, "team": "team", "host": None},
            "custom": {},
            "request": {
                "home_dir": "/tmp",
                "current_dir": "/repo",
                "caller_identity": caller,
                "caller_team": "team",
                "to": {"agent": assignee} if assignee else None,
                "message_source": {
                    "Template": {"var_file_values": values or {}, "explicit_values": {}}
                },
                "requires_ack": False,
                "task_id": task,
                "task_op": {"op": "close", "outcome": outcome}
                if hook == "task.close"
                else None,
                "dry_run": False,
            },
        }
    )


def setup_phase(path: Path) -> None:
    directory = path / ".atm-bd"
    directory.mkdir(exist_ok=True)
    (directory / "phase-lite.toml").write_text('phase = "lite"\n', encoding="utf-8")


def bead(
    stage: str,
    *,
    task_id: str = "t1",
    status: str = "closed",
    assignee: str = "dev",
    **metadata,
) -> dict:
    return {
        "id": task_id,
        "status": status,
        "assignee": assignee,
        "labels": [stage],
        "metadata": {"phase": "lite", **metadata},
    }


class FakeBd:
    def __init__(
        self, rows: dict[str, list[dict] | str], failures: set[str] = frozenset()
    ):
        self.rows, self.failures, self.calls = rows, failures, []

    def __call__(self, args, **kwargs):
        args = list(args)
        self.calls.append(args)
        if args[:2] == ["bd", "show"] and len(args) > 4:
            ids = args[2:-1]
            if any(key in self.failures for key in ids):
                return subprocess.CompletedProcess(args, 1, "", "bd unavailable")
            combined = [
                dict(row, id=row.get("id", ident))
                for ident in ids
                for row in self.rows.get(ident, [])
            ]
            return subprocess.CompletedProcess(args, 0, json.dumps(combined), "")
        key = args[2]
        if key in self.failures:
            return subprocess.CompletedProcess(args, 1, "", "bd unavailable")
        value = self.rows.get(key, [])
        if args[1] == "show" and isinstance(value, list):
            value = [dict(row, id=row.get("id", key)) for row in value]
        output = value if isinstance(value, str) else json.dumps(value)
        return subprocess.CompletedProcess(args, 0, output, "")


def reply_json(module, raw: str, cwd: Path, runner: FakeBd, hook=None) -> dict:
    return json.loads(
        module.run(
            stdin=raw, cwd=cwd, runner=runner, **({"hook": hook} if hook else {})
        )
    )


def refused(reply: dict, code: str) -> None:
    assert reply["result"] == "refused"
    assert reply["message"].startswith(f"{code}:")
