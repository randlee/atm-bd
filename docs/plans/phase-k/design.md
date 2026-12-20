# Phase k design

## k-1 (tally). Owned: python/atm_bd/queues_reminder.py, tests/python/test_queues_reminder.py
1. queues_reminder.py:
   - add a module-level `TIMEOUT_MS = 2500`, the same as route_hook.py:14;
   - pass `timeout=TIMEOUT_MS / 1000` to the `atm send` run;
   - on CalledProcessError, TimeoutExpired or OSError, return `{"stop": False, "cron-output": [{"kind": "error", "body": "QUEUES_REMINDER_SEND_FAILED: <error>; check atm and retry"}]}` instead of raising.
   - Offset any added lines inside the module; no cap raise.
2. Tests, all deterministic:
   - (a) data-driven over the cron and hook modules atm-bd registers (the CoreProfile.start command list's --module paths: queues_reminder.py and the lite cron or launcher): each has exactly one module-level TIMEOUT_MS assignment (ast);
   - (b) a runner that raises each of the three errors returns the typed error and sends nothing more.
3. Reproduce: a fake atm cron start check is not needed. Acceptance is test (a), plus hexide's dogfood of the next prerelease.
