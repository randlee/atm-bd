"""Lite dispatcher: close completed parents and assign ready named beads."""

import json
import subprocess
import sys
import tomllib
from pathlib import Path

from atm_bd.cron_errors import CronFailure
from atm_bd.doctor import doctor_reply
from atm_bd.phase import provider

CRON_TIMEOUT_MS = 30000
ROOT = Path(__file__).resolve().parent.parent


def command(*args):
    result = subprocess.run(
        args, capture_output=True, text=True, check=False, timeout=5
    )
    if result.returncode:
        raise RuntimeError(result.stderr or result.stdout)
    return json.loads(result.stdout) if result.stdout.strip() else None


def run(envelope, read=command):
    if envelope.get("hook") == "cron.stop":
        return {"stop": False}
    try:
        with (ROOT / "profile.toml").open("rb") as source:
            close_types = tomllib.load(source).get("close_types", [])
        phase = f"phase-{envelope['phase']}"
        beads = read(
            "bd", "ready", "-l", phase, "--exclude-label", "anchor", "-n", "0", "--json"
        )
        ready_ids = {row["id"] for row in beads}
        rows = read(
            "bd",
            "list",
            "-l",
            phase,
            "--exclude-label",
            "anchor",
            "--all",
            "-n",
            "0",
            "--json",
        )
        skips, closed, attempted = (
            [],
            {row["id"] for row in rows if row.get("status") == "closed"},
            set(),
        )
        parents = {row.get("parent") for row in rows if row.get("parent")}
        while ready_parents := [
            row
            for row in rows
            if row["id"] in parents
            and row["id"] in ready_ids
            and row.get("status") == "open"
            and not row.get("assignee")
            and row.get("issue_type") in close_types
            and row["id"] not in closed | attempted
            and all(
                child["id"] in closed
                for child in rows
                if child.get("parent") == row["id"]
            )
        ]:
            for parent in sorted(ready_parents, key=lambda row: row["id"]):
                ident = parent["id"]
                attempted.add(ident)
                did_close = False
                try:
                    children = read(
                        "bd",
                        "list",
                        "-l",
                        phase,
                        "--exclude-label",
                        "anchor",
                        "--parent",
                        ident,
                        "--all",
                        "-n",
                        "0",
                        "--json",
                    )
                    if children and all(
                        child.get("status") == "closed" for child in children
                    ):
                        read(
                            "bd",
                            "close",
                            ident,
                            "--reason",
                            "children closed",
                            "--json",
                        )
                        closed.add(ident)
                        did_close = True
                except Exception as error:  # noqa: BLE001 - one bead must not stop the tick
                    skips.append({"kind": "error", "body": f"skipped {ident}: {error}"})
                if did_close:
                    beads = read(
                        "bd",
                        "ready",
                        "-l",
                        phase,
                        "--exclude-label",
                        "anchor",
                        "-n",
                        "0",
                        "--json",
                    )
                    ready_ids = {row["id"] for row in beads}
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
        actions = []
        for bead in sorted(
            beads, key=lambda item: (item.get("priority", 0), item["id"])
        ):
            try:
                agent = bead.get("assignee")
                if not agent:
                    continue
                metadata = bead.get("metadata") or {}
                template = metadata.get("template")
                if any(t.get("task_id") == bead["id"] for t in opened) or sum(
                    aliases.get(t.get("assignee"), t.get("assignee"))
                    == aliases.get(agent, agent)
                    for t in opened
                ) >= caps.get(aliases.get(agent, agent), 2):
                    continue
                if not template:
                    continue
                path = (ROOT / template).resolve()
                if not path.is_relative_to(ROOT) or not path.is_file():
                    continue
                values = {
                    **(metadata or {}),
                    "task_id": bead["id"],
                    "assigned_by": "atm-bd-lite.cron",
                }
                if template == "templates/dev.xml.j2":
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
                request.update(to={"agent": agent, "team": team}, task_id=bead["id"])
                request.update(requires_ack=False, dry_run=False, nudge_mode="deferred")
                request["message_source"] = {"Template": source}
                actions.append(
                    {"command": "task.assign", "as": caller, "request": request}
                )
                opened.append(
                    {"task_id": bead["id"], "assignee": agent, "state": "assigned"}
                )
            except Exception as error:  # noqa: BLE001 - one bead must not stop the tick
                skips.append(
                    {"kind": "error", "body": f"skipped {bead['id']}: {error}"}
                )
        reply = (
            {"result": "handled", "atm-action": actions}
            if actions or skips
            else {"result": "pass-through"}
        )
        if skips:
            reply["cron-output"] = skips[:32]
        return reply
    except CronFailure as error:
        return {"result": "refused", "message": error.message()}
    except Exception as error:  # noqa: BLE001 - a failed bd call must be reported
        from shlex import join

        trace = error.__traceback__
        while trace:
            args = trace.tb_frame.f_locals.get("args")
            if isinstance(args, tuple) and args and args[0] == "bd":
                cmd = join(args)
                return {
                    "result": "refused",
                    "message": f"bd command failed: {cmd}: {error}. Run `{cmd}` in the repo; check bd is on PATH and the phase beads db opens.",
                }
            trace = trace.tb_next
        return {"result": "refused", "message": f"cron failed: {error}"}


if __name__ == "__main__":
    raw = sys.stdin.read()
    reply = doctor_reply(raw)
    print(json.dumps(reply if reply is not None else run(json.loads(raw))))
