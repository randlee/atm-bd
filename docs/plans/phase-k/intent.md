# Phase k (hotfix): queues reminder cron module rejected by atm 1.7.2

Request (ab-lead 01MA9JJ8P1SZ4CVGSN9FHSXH0R; issue #599, arch-hex): atm-bd start fails on atm 1.7.2 with "atm cron start: HOOK.MODULE_INVALID: .../atm_bd/queues_reminder.py: expected exactly one TIMEOUT_MS assignment". No phase can start, and it blocks 0.26.1.

Cause: phase j's queues_reminder.py (the module arch-ab wrote) has no module-level TIMEOUT_MS, and atm requires one in every hook module (route_hook.py:14, atm-bd-cron.py:4).

Base: develop 2f22ecde.
