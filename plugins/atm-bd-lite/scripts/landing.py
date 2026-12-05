"""Verify landed pull requests and journal Lite's landing closures."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from atm_bd.beads import BdCli
from atm_bd_types import Refusal, Report, Stage, Status, TaskState


def _merged_layers(repo: Path, repo_name: str, layers) -> bool:
    """Check every ledger PR in one provider request; never infer a merge from CI."""
    parts = repo_name.split("/")
    if len(parts) != 2 or not all(
        re.fullmatch(r"[A-Za-z0-9_.-]+", part) for part in parts
    ):
        raise ValueError("repo must be owner/name")
    if not layers:
        raise ValueError("the stack ledger has no layers")
    fields = []
    for index, layer in enumerate(layers):
        if not isinstance(layer.pr, int) or isinstance(layer.pr, bool) or layer.pr <= 0:
            raise ValueError("every stack layer needs a pull request number")
        if not isinstance(layer.head, str) or not re.fullmatch(
            r"[0-9a-fA-F]{40}", layer.head
        ):
            raise ValueError("every stack layer needs a recorded 40-hex head")
        fields.append(
            f"p{index}: pullRequest(number: {layer.pr}) {{ state headRefOid mergeCommit {{ oid }} }}"
        )
    query = (
        "query($owner:String!,$name:String!){repository(owner:$owner,name:$name){"
        + " ".join(fields)
        + "}}"
    )
    result = subprocess.run(
        [
            "gh",
            "api",
            "graphql",
            "-f",
            f"query={query}",
            "-f",
            f"owner={parts[0]}",
            "-f",
            f"name={parts[1]}",
        ],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
        timeout=8,
    )
    if result.returncode:
        raise ValueError(
            result.stderr.strip() or result.stdout.strip() or "provider request failed"
        )
    response = json.loads(result.stdout)
    if not isinstance(response, dict):
        raise TypeError("provider returned a non-object response")
    if response.get("errors"):
        raise ValueError("provider returned GraphQL errors")
    records = response["data"]["repository"]
    if not isinstance(records, dict):
        raise TypeError("provider did not return a repository")
    for index, layer in enumerate(layers):
        item = records[f"p{index}"]
        if not isinstance(item, dict) or item.get("state") not in {
            "OPEN",
            "CLOSED",
            "MERGED",
        }:
            raise ValueError(f"provider did not return PR {layer.pr}")
        if item["state"] != "MERGED":
            return False
        merge = item.get("mergeCommit")
        if (
            not isinstance(item.get("headRefOid"), str)
            or item["headRefOid"].lower() != layer.head.lower()
            or not isinstance(merge, dict)
            or not isinstance(merge.get("oid"), str)
            or not re.fullmatch(r"[0-9a-fA-F]{40}", merge["oid"])
        ):
            raise ValueError(f"PR {layer.pr} does not match the recorded merged layer")
    return True


def _completed_land_ids(beads, tasks, already_closed):
    if tasks is None:
        return set()
    done = {task.bead_id for task in tasks if task.state == TaskState.COMPLETE}
    active = {task.bead_id for task in tasks if task.state != TaskState.COMPLETE}
    return {
        bead.id
        for bead in beads
        if bead.stage == Stage.LAND
        and bead.status in (Status.OPEN, Status.IN_PROGRESS)
        and bead.id in done - active
        and all(blocker in already_closed for blocker in bead.open_blockers)
    }


def landed_pass(cache, beads, facts, already_closed, repo: Path):
    """Close completed land and the fully landed stack using guarded journal writes."""
    stack = getattr(facts, "stack", None)
    if stack is None or getattr(facts, "tasks", None) is None:
        return [], set()
    rows = tuple(beads)
    if not any(bead.stage == Stage.STACK for bead in rows):
        return [], set()
    closed = set(already_closed) | {
        bead.id for bead in rows if bead.status == Status.CLOSED
    }
    land = _completed_land_ids(rows, facts.tasks, closed)
    stack_id = stack.bead.id
    root = facts.phase_file.key("root")
    by_id = {bead.id: bead for bead in rows}
    stack_bead = by_id.get(stack_id)
    maybe_stack = (
        stack_bead is not None
        and stack_bead.status == Status.OPEN
        and not stack_bead.assignee
        and root is not None
    )
    if not land and not (
        maybe_stack
        and all(bead.id in closed or bead.id in {root, stack_id} for bead in rows)
    ):
        return [], set()
    try:
        name = facts.phase_file.key("repo")
        if not name:
            raise ValueError("phase file needs repo owner/name")
        if not _merged_layers(repo, name, stack.stack.layers):
            return [], set()
    except (
        OSError,
        subprocess.SubprocessError,
        ValueError,
        KeyError,
        TypeError,
    ) as error:
        return [
            Report(
                "cron:land:provider",
                "provider",
                stack_id,
                f"Cannot verify merged stack: {error}. Check provider access and the stack ledger, then retry.",
            )
        ], set()
    reports, written = [], set()
    for bead_id in sorted(land):
        refusal = cache.close(
            by_id[bead_id],
            reason="landing task completed and stack pull requests merged",
        )
        if refusal is None:
            written.add(bead_id)
        else:
            reports.append(
                Report(f"cron:land:{bead_id}", "cache", bead_id, refusal.message())
            )
    # A journal write is not proof that bd applied it. Never close the stack
    # until every LAND bead is observed closed in the authoritative store.
    land_rows = [bead for bead in rows if bead.stage == Stage.LAND]
    live = BdCli(repo, facts.phase)
    confirmed = not written and all(
        not isinstance(row := live.show(bead.id), Refusal)
        and row.status == Status.CLOSED
        for bead in land_rows
    )
    if (
        confirmed
        and maybe_stack
        and all(bead.id in closed or bead.id in {root, stack_id} for bead in rows)
        and all(blocker in closed for blocker in stack_bead.open_blockers)
    ):
        refusal = cache.close(stack_bead, reason="all stack pull requests merged")
        if refusal is None:
            written.add(stack_id)
        else:
            reports.append(
                Report(f"cron:land:{stack_id}", "cache", stack_id, refusal.message())
            )
    return reports, written
