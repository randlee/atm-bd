"""Mailbox-backed cron reminders until ATM owns durable nag scheduling."""

from datetime import UTC, datetime, timedelta

from .cron_collect import _atm


def nag(
    key, task_id, holder, lead, message, min_interval=180, escalate_after=600, *, since, team, clock=None, runner=None
):
    """Remind the holder and escalate once, using ATM mailbox history as the only state."""
    # Temporary bridge: https://github.com/randlee/atm-core/issues/2710
    now = (clock or (lambda: datetime.now(UTC)))()
    run = runner or (lambda args: _atm(args, None))

    def send(args):
        if runner:
            return runner(args, identity=sender, team=team)
        return _atm(args, None, identity=sender, team=team)

    started = datetime.fromisoformat(since) if isinstance(since, str) else since
    elapsed = now - started
    recent = (now - timedelta(seconds=min_interval)).isoformat().replace("+00:00", "Z")
    rows = run(["list", holder, "--all", "--task", task_id, "--contains", key, "--since", recent, "--json"])
    sender = lead.split("@", 1)[0] if lead else None
    lead_target = lead.split("@", 1)[0] if lead else None
    if not rows["rows"]:
        # Workaround for https://github.com/randlee/atm-core/issues/2713.
        args = ["send", holder, f"[{key}] {message}"]
        if sender:
            args.extend(["--as", sender])
        args.extend(["--task-id", task_id, "--json"])
        if sender:
            send(args)
        else:
            run(args)
    if not lead:
        raise ValueError("set phase-lead in the phase file")
    if elapsed >= timedelta(seconds=escalate_after):
        marker = f"{key}:escalation"
        rows = run(["list", lead_target, "--all", "--task", task_id, "--contains", marker, "--json"])
        if not rows["rows"]:
            # Workaround for https://github.com/randlee/atm-core/issues/2713.
            send(["send", lead_target, f"[{marker}] {message}", "--as", sender, "--task-id", task_id, "--json"])


def nag_closed_tasks(tasks, beads, lead, team, *, clock=None, runner=None):
    """Nag open tasks whose matching bead is closed, including beads from other phases."""
    by_id = {bead["id"]: bead for bead in beads}
    skips = []
    for task in tasks:
        bead_id = task.get("bead_id") or task.get("task_id")
        bead = by_id.get(bead_id, {})
        if task.get("state", "").lower() not in ("assigned", "active") or bead.get("status") != "closed":
            continue
        try:
            task_id, holder = task["task_id"], task["assignee"]
            nag(
                f"bead-closed:{bead_id}:{bead['closed_at']}",
                task_id,
                holder.split("@", 1)[0],
                lead,
                f"bead {bead_id} is closed; close task {task_id} with atm task close",
                since=bead["closed_at"],
                team=team,
                clock=clock,
                runner=runner,
            )
        except Exception as error:  # noqa: BLE001 - one bad condition must not stop the tick
            skips.append(
                {
                    "kind": "error",
                    "body": f"NAG_FAILED: {bead_id}: {error}. "
                    + ("" if not lead else "Check ATM and bead closure time, then retry."),
                }
            )
    return skips
