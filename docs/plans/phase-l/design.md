# Phase l design

## l-1 (tally). Owned: python/atm_bd/profile.py (CoreProfile.start reminder lines), python/atm_bd/atm.py (stop_commands), python/atm_bd/queues_reminder.py (phase line), tests/python/test_queues_reminder.py
- Register the reminder under its own cron phase key, `f"{name}-queues"`. Phase x triggers then never reach it. Nothing else in start changes.
- `atm.stop_commands(phase)` also runs `atm cron end --phase <phase>-queues`.
- queues_reminder.py: `phase = envelope.get("phase", "").removesuffix("-queues")`, so it still reads `.atm-bd/phase-<x>.toml`.
- Tests, deterministic and with a fake atm runner (no daemon):
  - (a) start's commands register queues-reminder with `--phase <x>-queues` and the phase cron with `--phase <x>`;
  - (b) stop_commands ends both `<x>` and `<x>-queues`;
  - (c) an envelope with phase `<x>-queues` reads `.atm-bd/phase-<x>.toml` and sends once to that lead.
- No state files and no added hook or cron logic. Offset any added lines in the touched modules; no cap raise.
- Acceptance includes hexide's dogfood of the next prerelease: one reminder per 15 minutes across task closes.
