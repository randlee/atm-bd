"""task.assign: the same check as task.start, against the assignee."""

import atm_bd_types as types
from runpy import run_path
from pathlib import Path

if __name__ == "__main__":
    start = run_path(str(Path(__file__).with_name("atm-bd-task-start-hook-impl.py")))
    print(start["run"](hook=types.Hook.TASK_ASSIGN))
