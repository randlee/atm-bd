# m-status demo (scratch)

Real read-only runs of `phase_status.read` + `render` against /Users/randlee/github/atm-bd on 2026-12-20, driven by a script that times each `command.run` call. The first command in each block is the open-phase read `atm-bd queues` already makes (it supplies `open_rows`); the rest are what `phase_status` adds.

Shape facts: bd has no cancelled status; a cancelled bead is `status: closed` with `close_reason` starting `cancelled`. A missing root makes `bd show` exit 1 with "not found" on stderr. `atm cron list --phase <x> --json` is a bare array of rows (id, generation, team, phase, name, cron_expr, module_path, cwd, args, timeout_ms, jitter_s, custom, stop, active, created_by, created_at, last_run_at, last_outcome, ended_at); `active` decides running.

### phase e (abd-phase-e)

Commands:

- `bd --readonly list -l phase-e --exclude-label anchor -n 0 --json` — 5.21s
- `bd --readonly show abd-phase-e --json` — 0.37s
- `bd --readonly list -l phase-e --status closed --exclude-label anchor -n 0 --json` — 0.32s
- `atm cron list --phase e --json` — 0.02s
- `atm cron list --phase e-queues --json` — 0.01s

Output (exit 0):

```
phase e is closed (closed 2026-12-20T00:27:25Z)
title: Phase e: P1 #540 plan folder comes from the phase file's plan
close reason: phase e complete: #564 merged 4d981005, report #565
sprints done 6; beads closed 61, cancelled 7; findings 15
still open: none
```

### phase k (abd-phase-k)

Commands:

- `bd --readonly list -l phase-k --exclude-label anchor -n 0 --json` — 0.43s
- `bd --readonly show abd-phase-k --json` — 0.73s
- `bd --readonly list -l phase-k --status closed --exclude-label anchor -n 0 --json` — 2.17s
- `atm cron list --phase k --json` — 0.02s
- `atm cron list --phase k-queues --json` — 0.06s

Output (exit 0):

```
phase k is closed (closed 2026-12-20T12:21:11Z)
title: Phase k (hotfix): queues reminder module needs TIMEOUT_MS (#599)
close reason: phase k complete: #601 17f77120, report #604
sprints done 1; beads closed 12, cancelled 0; findings 0
still open: none
```

### phase l (abd-phase-l)

Commands:

- `bd --readonly list -l phase-l --exclude-label anchor -n 0 --json` — 1.48s
- `bd --readonly show abd-phase-l --json` — 0.54s
- `bd --readonly list -l phase-l --status closed --exclude-label anchor -n 0 --json` — 0.30s
- `atm cron list --phase l --json` — 0.08s
- `atm cron list --phase l-queues --json` — 0.02s

Output (exit 0):

```
phase l is closed (closed 2026-12-20T12:53:03Z)
title: Phase l (hotfix): queues reminder storm (#602)
close reason: phase l complete: #605 d973fd4d, report #606
sprints done 1; beads closed 12, cancelled 0; findings 0
still open: none
```

### phase zz (abd-phase-zz)

Commands:

- `bd --readonly list -l phase-zz --exclude-label anchor -n 0 --json` — 0.43s
- `bd --readonly show abd-phase-zz --json` — 0.56s

Output (exit 2):

```
phase zz has no root bead abd-phase-zz: pour it, or restore it if it was removed
```

