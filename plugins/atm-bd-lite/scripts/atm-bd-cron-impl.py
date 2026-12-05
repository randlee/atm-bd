"""Lite cron entry: the shared tick with the lite profile's decision."""

import os

from atm_bd import cron

CRON_TIMEOUT_MS = 30000

if __name__ == "__main__":
    # Test-only override: the cron daemon clears this variable and uses the default 4s timeout.
    cron.main(sync_timeout_seconds=cron.sync_timeout_from_env(os.environ))
