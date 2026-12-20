import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path

TIMEOUT_MS = 2500


def reply(envelope: dict, repo: Path, runner=subprocess.run) -> dict:
    phase = envelope.get("phase", "").removesuffix("-queues")
    if envelope.get("hook") == "cron.stop":
        return {"stop": False}
    config = tomllib.loads((repo / ".atm-bd" / f"phase-{phase}.toml").read_text())
    if not (lead := config.get("phase-lead")):
        body = f"PHASE_CONFIG_INVALID: set phase-lead in .atm-bd/phase-{phase}.toml"
        return {"stop": False, "cron-output": [{"kind": "error", "body": body}]}
    args, env = ["atm", "send", lead, f"run atm-bd queues --phase {phase}"], {**os.environ, "ATM_TEAM": config["team"]}
    try:
        runner(args, cwd=repo, env=env, capture_output=True, text=True, check=True, timeout=TIMEOUT_MS / 1000)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as error:
        body = f"QUEUES_REMINDER_SEND_FAILED: {error}; check atm and retry"
        return {"stop": False, "cron-output": [{"kind": "error", "body": body}]}
    return {"result": "pass-through"}


if __name__ == "__main__":
    print(json.dumps(reply(json.loads(sys.stdin.read() or "{}"), Path.cwd())))
