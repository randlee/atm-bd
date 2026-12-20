import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path


def reply(envelope: dict, repo: Path, runner=subprocess.run) -> dict:
    phase = envelope.get("phase", "")
    if envelope.get("hook") == "cron.stop":
        return {"stop": False}
    config = tomllib.loads((repo / ".atm-bd" / f"phase-{phase}.toml").read_text())
    if not (lead := config.get("phase-lead")):
        body = f"PHASE_CONFIG_INVALID: set phase-lead in .atm-bd/phase-{phase}.toml"
        return {"stop": False, "cron-output": [{"kind": "error", "body": body}]}
    args, env = ["atm", "send", lead, f"run atm-bd queues --phase {phase}"], {**os.environ, "ATM_TEAM": config["team"]}
    runner(args, cwd=repo, env=env, capture_output=True, text=True, check=True)
    return {"result": "pass-through"}


if __name__ == "__main__":
    print(json.dumps(reply(json.loads(sys.stdin.read() or "{}"), Path.cwd())))
