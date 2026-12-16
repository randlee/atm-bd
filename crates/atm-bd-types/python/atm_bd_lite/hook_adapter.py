"""Run the real lite close hook with controlled, in-memory command results."""

import json
import runpy
import subprocess
import tempfile
from pathlib import Path


def adapter(script: Path):
    hook = runpy.run_path(str(script))["run"]

    def run(scenario: dict[str, str]) -> dict:
        request = {
            "schema_version": "1.0.0",
            "hook": "task.close",
            "team": "team",
            "phase": "lite",
            "caller": {"identity": "dev", "team": "team", "host": None},
            "custom": {},
            "request": {
                "home_dir": "/tmp",
                "current_dir": "/repo",
                "caller_identity": "dev",
                "caller_team": "team",
                "to": None,
                "message_source": {
                    "Template": {
                        "var_file_values": {
                            "head": "a" * 40 if scenario["evidence"] == "valid" else "bad",
                            "ids": {"valid": [], "invalid": [None], "missing": ["f1"], "blocking": ["f1"]}[
                                scenario["findings"]
                            ],
                        },
                        "explicit_values": {},
                    }
                },
                "requires_ack": False,
                "task_id": "t1",
                "task_op": {"op": "close", "outcome": scenario["outcome"]},
                "dry_run": False,
            },
        }
        bead = {
            "id": "t1",
            "status": scenario["status"],
            "assignee": None if scenario["children"] == "present" else "dev",
            "labels": ["stage:" + scenario["stage"]],
            "metadata": {
                "phase": "other" if scenario["phase"] == "other" else "lite",
                "sprint_bead": "s1",
                "hold_for_children": scenario["children"] == "present",
            },
        }

        def runner(args, **kwargs):
            if scenario["read"] == "fails":
                return subprocess.CompletedProcess(args, 1, "", "offline")
            if args[1] == "list":
                rows = [{"id": "child"}]
            elif "t1" in args:
                rows = [bead]
            else:
                rows = [{"id": "s1", "dependencies": []}]
                if scenario["findings"] == "blocking":
                    rows.append({"id": "f1", "metadata": {"severity": "blocking"}})
            return subprocess.CompletedProcess(args, 0, json.dumps(rows), "")

        with tempfile.TemporaryDirectory(prefix="atm-bd-hook-") as temporary:
            root = Path(temporary)
            (root / ".atm-bd").mkdir()
            if scenario["phase"] != "missing":
                (root / ".atm-bd/phase-lite.toml").write_text('phase = "lite"\n')
            raw = "{}" if scenario["request"] == "invalid" else json.dumps(request)
            reply = json.loads(hook(raw, root, runner))
        return {
            "result": reply["result"],
            "error": reply.get("message", "").partition(":")[0],
            "actions": [action["command"] for action in reply.get("atm-action", [])],
        }

    return run
