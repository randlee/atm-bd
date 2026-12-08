"""Controlled inputs for the lite scratch-phase end-to-end test (abd-ye4).

Nothing here waits on a clock or a daemon: each cron tick is a direct `decide`
call, and `atm` is a stub executable that keeps its registrations in a file.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, replace
from pathlib import Path
from types import SimpleNamespace

from atm_bd.beads import CachedBead
from atm_bd_types import CheckState, Stage, Status, TaskFact, TaskState

PHASE = "lite"
TEAM = "test-team"
HEAD = "0123456789abcdef0123456789abcdef01234567"
MEMBERS = {"lead": "lead", "dev": "dev", "qa": "qa"}

_STUB_ATM = """
import json, os, sys
from pathlib import Path

store = Path(__file__).with_name("atm-state.json")
state = json.loads(store.read_text()) if store.exists() else {"hook": [], "cron": []}
args = sys.argv[1:]

def option(name):
    return args[args.index(name) + 1]

team = os.environ.get("ATM_TEAM")
if Path(__file__).with_name("require-identity").exists() and os.environ.get("ATM_IDENTITY") != "lead":
    sys.exit("caller identity missing from atm child")
state.setdefault("tasks", [])
state.setdefault("messages", [])
if args[:2] == ["task", "list"]:
    print(json.dumps(state["tasks"]))
elif args[:2] == ["task", "assign"]:
    task_id = option("--task-id")
    state["tasks"] = [row for row in state["tasks"] if row["task_id"] != task_id]
    state["tasks"].append({"task_id": task_id, "assignee": args[2], "state": "assigned", "team": team})
    sys.stdin.read()
elif args[0] == "send":
    state["messages"].append({"to": args[1], "body": sys.stdin.read()})
elif args[0] == "members":
    members = __MEMBERS__
    print(json.dumps({"members": [{"name": n, "agent_type": t} for n, t in members.items()]}))
elif args[0] == "list":
    print(json.dumps({"count": 0, "rows": [], "bucket_counts": {"unread": 0, "pending_ack": 0, "history": 0}}))
elif args[0] in ("hook", "cron") and args[1] == "list":
    print(json.dumps([r for r in state[args[0]] if r["phase"] == option("--phase")]))
elif args[:2] in (["hook", "register"], ["cron", "start"]):
    row = {"team": team, "phase": option("--phase"), "active": True,
           "module_path": option("--module"), "cwd": str(Path(option("--cwd")).resolve())}
    if args[0] == "hook":
        row["hook"] = args[2]
    else:
        row.update(name=args[2], cron_expr=option("--cron"))
    state[args[0]].append(row)
elif args[:2] in (["hook", "disable"], ["cron", "end"]):
    for row in state[args[0]]:
        if row["team"] == team and row["phase"] == option("--phase"):
            row["active"] = False
else:
    sys.exit(f"stub atm: unsupported command {args}")
store.write_text(json.dumps(state))
"""


def install_stub_atm(directory: Path) -> Path:
    """Write an executable `atm` into `directory` and return that directory."""
    directory.mkdir()
    script = directory / "atm"
    body = _STUB_ATM.replace("__MEMBERS__", repr(MEMBERS))
    script.write_text(f"#!{sys.executable}\n{body}", encoding="utf-8")
    script.chmod(0o755)
    return directory


def install_stub_bd(directory: Path) -> None:
    """Add a `bd` that lists no beads; `start` only checks that the list parses."""
    script = directory / "bd"
    script.write_text(f"#!{sys.executable}\nprint('[]')\n", encoding="utf-8")
    script.chmod(0o755)


def _bead(bead_id, stage, assignee=None, **fields) -> CachedBead:
    values = {
        "title": bead_id,
        "status": Status.OPEN,
        "priority": 2,
        "branch": None,
        "worktree": f"/tmp/{bead_id}",
        "base_commit": "0123456789abcdef0123456789abcdef01234567",
        "parent_id": None,
        "checked_bead": None,
        "open_blockers": (),
    }
    values.update(fields)
    return CachedBead(id=bead_id, stage=stage, assignee=assignee, **values)


class ScratchPhase:
    """One sprint (dev -> qa -> land) held in memory, plus the ATM tasks for it."""

    def __init__(self) -> None:
        self.beads = {
            bead.id: bead
            for bead in (
                _bead("root", Stage.OTHER),
                _bead("sprint-1", Stage.OTHER, title="sprint 1", parent_id="root"),
                _bead(
                    "dev-1", Stage.DEV, "dev", parent_id="sprint-1", branch="feature/s1"
                ),
                _bead(
                    "qa-1",
                    Stage.QA,
                    "qa",
                    parent_id="sprint-1",
                    checked_bead="dev-1",
                    open_blockers=("dev-1",),
                ),
                _bead(
                    "land-1",
                    Stage.LAND,
                    "lead",
                    parent_id="root",
                    open_blockers=("qa-1",),
                ),
            )
        }
        self.tasks: dict[str, TaskFact] = {}

    def list(self) -> list[CachedBead]:
        return list(self.beads.values())

    def close(self, bead: CachedBead):
        self.set_closed(bead.id)

    def close_handle(self) -> None:
        pass

    def set_closed(self, bead_id: str) -> None:
        self.beads[bead_id] = replace(self.beads[bead_id], status=Status.CLOSED)

    def assigned(self, bead_id: str, assignee: str) -> None:
        self.tasks[bead_id] = TaskFact(bead_id, assignee, TaskState.ASSIGNED, bead_id)

    def complete(self, bead_id: str) -> None:
        """Stand-in for an accepted task close: the task completes and the bead closes."""
        del self.tasks[bead_id]
        self.set_closed(bead_id)


@dataclass(frozen=True)
class _PhaseFile:
    repo: str
    profile: str = "lite"
    phase_lead: str = "lead"
    root: str = "root"

    def key(self, name: str) -> str | None:
        return {"repo": self.repo, "team": TEAM, "root": self.root}.get(name)


def facts(phase: ScratchPhase, repo: Path):
    """The cron inputs for one tick, with a recorded review layer and passing checks."""
    layer = SimpleNamespace(pr=1, branch="feature/s1", head=HEAD)
    return SimpleNamespace(
        phase=PHASE,
        tasks=list(phase.tasks.values()),
        phase_file=_PhaseFile(str(repo)),
        stack=SimpleNamespace(stack=SimpleNamespace(layers=[layer]), trunk="main"),
        top_checks=SimpleNamespace(head=HEAD, state=CheckState.PASSING),
    )
