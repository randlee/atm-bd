"""Lite dispatcher: close completed parents and assign ready named beads."""

import json
import subprocess
import sys
from pathlib import Path

from atm_bd.beads import Cache
from atm_bd.cron_errors import CronFailure
from atm_bd.doctor import doctor_reply
from atm_bd.phase import provider
from atm_bd_types import Refusal, Status

CRON_TIMEOUT_MS = 30000
ROOT = Path(__file__).resolve().parent.parent


def command(*args):
    result = subprocess.run(
        args, capture_output=True, text=True, check=False, timeout=5
    )
    if result.returncode:
        raise RuntimeError(result.stderr or result.stdout)
    return json.loads(result.stdout) if result.stdout.strip() else None


def run(envelope, cache_factory=Cache.for_phase, read=command):
    if envelope.get("hook") == "cron.stop":
        return {"stop": False}
    cache = None
    try:
        cache = cache_factory(envelope["phase"])
        if isinstance(cache, Refusal) or isinstance(beads := cache.list(), Refusal):
            return {"result": "pass-through"}
        team = envelope["team"]
        tasks = read("atm", "task", "list", "--all", "--team", team, "--json")
        members = read("atm", "members", "--team", team, "--json")["members"]
        opened = [
            task
            for task in tasks
            if task.get("state", "").lower() in ("assigned", "active")
        ]
        caps = {}
        aliases = {}
        for member in members:
            extra = member.get("extra")
            limit = extra.get("max_tasks", 1) if isinstance(extra, dict) else 1
            if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
                limit = 1
            name = member.get("name") or member.get("alias")
            for alias in (member.get("name"), member.get("alias")):
                if alias:
                    aliases[alias] = name
                    caps[name] = 2 * limit
        skips = []
        by_id = {bead.id: bead for bead in beads}
        parents = {bead.parent_id for bead in beads if bead.parent_id in by_id}
        closed = {bead.id for bead in beads if bead.status == Status.CLOSED}
        attempted = set()
        while ready := [
            bead
            for bead in beads
            if bead.id in parents
            and bead.id not in closed | attempted
            and not bead.assignee
            and all(child.id in closed for child in beads if child.parent_id == bead.id)
            and all(blocker in closed for blocker in bead.open_blockers)
        ]:
            for bead in sorted(ready, key=lambda item: item.id):
                attempted.add(bead.id)
                try:
                    current = read("bd", "show", bead.id, "--json")
                    children = read(
                        "bd", "list", "--parent", bead.id, "--all", "-n", "0", "--json"
                    )
                    if (
                        current
                        and current[0].get("status") != "closed"
                        and not current[0].get("assignee")
                        and children
                        and all(c.get("status") == "closed" for c in children)
                    ):
                        read(
                            "bd",
                            "close",
                            bead.id,
                            "--reason",
                            "children closed",
                            "--json",
                        )
                        closed.add(bead.id)
                except Exception as error:  # noqa: BLE001 - one bead must not stop the tick
                    skips.append(
                        {"kind": "error", "body": f"skipped {bead.id}: {error}"}
                    )
        actions = []
        for bead in sorted(beads, key=lambda item: (item.priority, item.id)):
            try:
                agent = bead.assignee
                if (
                    not agent
                    or bead.status != Status.OPEN
                    or bead.id in closed
                    or any(b not in closed for b in bead.open_blockers)
                ):
                    continue
                if any(t.get("task_id") == bead.id for t in opened) or sum(
                    aliases.get(t.get("assignee"), t.get("assignee"))
                    == aliases.get(agent, agent)
                    for t in opened
                ) >= caps.get(aliases.get(agent, agent), 2):
                    continue
                if not bead.template:
                    continue
                path = (ROOT / bead.template).resolve()
                if not path.is_relative_to(ROOT) or not path.is_file():
                    continue
                values = {
                    **(bead.metadata or {}),
                    "task_id": bead.id,
                    "assigned_by": "atm-bd-lite.cron",
                }
                if bead.template == "templates/dev.xml.j2":
                    values["provider"] = {
                        "create": provider(Path.cwd(), envelope["phase"])["create"]
                    }
                source = {"canonical_template_path": str(path), "input_defaults": {}}
                source.update(canonical_template_root=str(ROOT), var_file_values={})
                source.update(
                    raw_file_bytes=list(path.read_bytes()), environment_values={}
                )
                source["explicit_values"] = values
                caller = envelope["caller"]["identity"]
                request = {"home_dir": str(Path.home()), "current_dir": str(Path.cwd())}
                request.update(caller_identity=caller, caller_team=team)
                request.update(to={"agent": agent, "team": team}, task_id=bead.id)
                request.update(requires_ack=False, dry_run=False, nudge_mode="deferred")
                request["message_source"] = {"Template": source}
                actions.append(
                    {"command": "task.assign", "as": caller, "request": request}
                )
                opened.append(
                    {"task_id": bead.id, "assignee": agent, "state": "assigned"}
                )
            except Exception as error:  # noqa: BLE001 - one bead must not stop the tick
                skips.append({"kind": "error", "body": f"skipped {bead.id}: {error}"})
        reply = (
            {"result": "handled", "atm-action": actions}
            if actions
            else {"result": "pass-through"}
        )
        if skips:
            reply["cron-output"] = skips[:32]
        return reply
    except CronFailure as error:
        return {"result": "refused", "message": error.message()}
    except Exception:  # noqa: BLE001 - a failed tick does not emit partial assignments
        return {"result": "pass-through"}
    finally:
        if cache is not None and not isinstance(cache, Refusal):
            cache.close_handle()


if __name__ == "__main__":
    raw = sys.stdin.read()
    reply = doctor_reply(raw)
    print(json.dumps(reply if reply is not None else run(json.loads(raw))))
