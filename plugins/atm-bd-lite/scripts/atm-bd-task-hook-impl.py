# /// script
# requires-python = ">=3.11"
# dependencies = ["atm-bd-types==0.4.0"]
# ///
"""Lite policy for the shared dev/fix task.close hook."""

TIMEOUT_MS = 2500

from atm_bd.hook import run
from atm_bd_lite import PhaseProfile

if __name__ == "__main__":
    print(run(PhaseProfile()))
