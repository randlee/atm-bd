import os, sys

os.execv(sys.executable, [sys.executable, "-m", "mini.cron_impl"])
