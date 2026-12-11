"""Lite dispatcher: close completed parents and assign ready named beads."""

import json
import subprocess
import sys
from pathlib import Path

from atm_bd.cron_collect import assign_actions, close_parents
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
        close_parents(envelope["phase"], ROOT)
        phase = f"phase-{envelope['phase']}"
        beads = read(
            "bd", "ready", "-l", phase, "--exclude-label", "anchor", "-n", "0", "--json"
        )

        def extra_values(bead):
            if (bead.get("metadata") or {}).get("template") == "templates/dev.xml.j2":
                return {
                    "provider": {
                        "create": provider(Path.cwd(), envelope["phase"])["create"]
                    }
                }
            return {}

        actions, skips = assign_actions(
            envelope, beads, ROOT, "atm-bd-lite.cron", extra_values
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
