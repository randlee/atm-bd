# Phase j design

## j-1: CODEOWNERS (tally). Owned: .github/CODEOWNERS
Line numbers are from develop beee2f6c.
- L12 /scripts/build-site.py -> /python/atm_bd/site_build.py
- L13 /scripts/generate-release-reports.py -> /python/atm_bd/reports/release_reports.py
- L15 /python/atm_bd/hook.py -> two rows, /python/atm_bd/hook_protocol.py and /python/atm_bd/route_hook.py
- L24 /plugins/atm-bd-lite/tests/test_e2e_*.py -> /plugins/atm-bd-lite/tests/test_*_e2e.py
- Delete L23 test_ownership.py, L25 e2e_fixtures.py, L27 test_shared_hook.py, L29 /tests/fixtures/scripts/, L37 test_close_hook.py and L38 /python/atm_bd/git.py.
- Acceptance: every remaining row matches at least one `git ls-files` path, shown in the PR as a per-row count. Leave the other rows and the owners unchanged.

## j-2: queues reminder cron (ledger). Owned: python/atm_bd/profile.py (CoreProfile.start only), the new python/atm_bd/queues_reminder.py and tests/python/test_queues_reminder.py
- CoreProfile.start (profile.py:107) also appends `atm.cron_command("queues-reminder", "0 */15 * * * *", <path of atm_bd/queues_reminder.py>, name, repo)`, for every profile. The phase cron line stays unchanged.
- queues_reminder.py: read `phase-lead` and `team` from `.atm-bd/phase-<x>.toml` (no bd call), then run `atm send <phase-lead> "run atm-bd queues --phase <x>"` once and return. Nothing else. A missing phase-lead is a typed error with its remedy.
- Stop: the core already runs `atm cron end --phase <x>` (atm.py stop_commands), which ends both crons. Test that rather than adding code.
- Tests, with controlled inputs and no timing:
  1. start's command list contains the queues-reminder cron with `0 */15 * * * *` and that module;
  2. stop_commands ends all of the phase's crons;
  3. running the module against a fake runner sends exactly one message, with that text, to the phase lead;
  4. a missing phase-lead raises the typed error.
- Offset additions with deletions in the touched modules (no cap raise).
