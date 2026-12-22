import json
import os
import sys
import tomllib
from pathlib import Path

from atm_bd.collectors import failed
from atm_bd.command import Err, run_result

TIMEOUT_MS = 2500


def reply(envelope: dict, repo: Path, runner=run_result) -> dict:
    phase = envelope.get("phase", "").removesuffix("-queues")
    if envelope.get("hook") == "cron.stop":
        return {"stop": False}
    config = tomllib.loads((repo / ".atm-bd" / f"phase-{phase}.toml").read_text())
    if not (lead := config.get("phase-lead")):
        body = f"PHASE_CONFIG_INVALID: set phase-lead in .atm-bd/phase-{phase}.toml"
        return {"stop": False, "cron-output": [{"kind": "error", "body": body}]}
    args, env = ["atm", "send", lead, f"run atm-bd queues --phase {phase}"], {**os.environ, "ATM_TEAM": config["team"]}
    if isinstance(done := runner(args, "check atm and retry", cwd=repo, env=env, timeout_s=TIMEOUT_MS / 1000), Err):
        body = f"QUEUES_REMINDER_SEND_FAILED: {failed('atm', 'atm send', done.error, '').error}; check atm and retry"
        return {"stop": False, "cron-output": [{"kind": "error", "body": body}]}
    return {"result": "pass-through"}


if __name__ == "__main__":
    print(json.dumps(reply(json.loads(sys.stdin.read() or "{}"), Path.cwd())))
