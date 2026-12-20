import os, sys

os.execv(sys.executable, [sys.executable, "-m", "mini.task_start_impl"])
