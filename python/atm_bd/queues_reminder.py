import os
import subprocess
import tomllib
from pathlib import Path


def send_reminder(phase: str, repo: Path, runner=subprocess.run) -> None:
    config = tomllib.loads((repo / ".atm-bd" / f"phase-{phase}.toml").read_text())
    lead, team = config.get("phase-lead"), config.get("team")
    if not lead:
        raise ValueError(f"PHASE_CONFIG_INVALID: set phase-lead in phase-{phase}.toml")
    args = ["atm", "send", lead, f"run atm-bd queues --phase {phase}"]
    runner(args, cwd=repo, env={**os.environ, "ATM_TEAM": team}, capture_output=True, text=True, check=True)


if __name__ == "__main__":
    send_reminder(os.environ["ATM_PHASE"], Path.cwd())
    print('{"result":"pass-through"}')
