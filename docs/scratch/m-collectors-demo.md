# Scratch demo: parallel queue collectors (scratch/m-collectors)

Real output from `queues.main` on this branch, run 2026-12-20 with repo_root = this worktree (the cache
landed in the worktree's ignored `.atm-bd/bead-queues/`; the main checkout was not touched). The driver is a
ten-line script that calls `queues.main(args, repo_root=...)` and prints the exit code and monotonic wall time.
Phase m's `phase-m.toml` exists only in the main checkout, so it was copied (uncommitted) into the worktree.
Failures are PATH shims in a scratchpad: `slowbd/bd` sleeps 30 s, `downbd/bd` prints a dolt connection
refusal and exits 1, `downatm/atm` prints a daemon refusal and exits 1.

## Calls and timeouts

| collector | calls | bound per call | why |
|---|---|---|---|
| bd | 2, in parallel, both `-l phase-<x>`: `bd --readonly list --all ...` and `bd --readonly ready ...` | 20 s (`command.DEFAULT_TIMEOUT_S`) | Rand ruling: at least 20 s per bd call |
| atm | 1: `atm task list --all --json` | 10 s | local daemon/file read |
| stack (with `--stack`) | the existing `stacks()` (git worktree list, gh stack view, ...) | 20 s each | unchanged; another branch replaces it |
| host | none (in-process `os.getloadavg`, `shutil.disk_usage`) | - | - |

All collectors start together. Worst case: 20 s (bd calls run side by side; atm's 10 s overlaps). The
earlier blockers and closed-id lookups are gone, so nothing follows the bd calls. With `--stack` the stack
collector waits for bd's rows (it needs the layer list), so its own calls come after bd.

## Open phase: m (its root bead abd-phase-m does not exist in bd, so bd reports a failure; no cache yet)

```
Bead queues · descendants of abd-phase-m · 2026-12-20T18:14:51Z · NO bead states (no cache)
host: load 41.6 on 18 cores (231%) · disk 1386.3 GB free of 3996 GB (35%)
ALERT bd unavailable: bd list: root bead abd-phase-m is missing or lacks phase-m: restore the phase root
stack: not checked (--stack reads it)

  queue                                      count  next actor
  In flight (ATM task open)                      0  assignee
  ATM task open, bead closed                     ?  assignee (close task)
  Active task, assignee stopped (reminders unanswered)     0  lead -> re-engage assignee
  Claimed (in_progress), no ATM task             ?  lead (verify)
  Plan review ready -> needs dispatch            ?  lead -> quality-mgr
  Dev ready -> needs dispatch                    ?  lead -> dev
  Dev complete -> needs QA dispatch              ?  lead -> quality-mgr
  QA FAIL -> fix ready, needs dispatch           ?  lead -> dev
  Finding -> needs fix dispatch                  ?  lead -> dev
  Minor finding (backlog)                        ?  lead (schedule)
  All children closed -> close it                ?  lead
  Other ready, no task                           ?  lead
  Stack needs the stack writer                   ?  lead (stack writer)
  Not ready (prerequisite open)                  ?  -
[exit 3 · wall 0.3s]
```

## Closed phase: l (root closed; `bd list --all` now returns it, so the closed-root refusal no longer fires)

```
Bead queues · descendants of abd-phase-l · 2026-12-20T18:14:51Z
host: load 41.6 on 18 cores (231%) · disk 1386.3 GB free of 3996 GB (35%)
stack: not checked (--stack reads it)

  queue                                      count  next actor
  In flight (ATM task open)                      0  assignee
  ATM task open, bead closed                     0  assignee (close task)
  Active task, assignee stopped (reminders unanswered)     0  lead -> re-engage assignee
  Claimed (in_progress), no ATM task             0  lead (verify)
  Plan review ready -> needs dispatch            0  lead -> quality-mgr
  Dev ready -> needs dispatch                    0  lead -> dev
  Dev complete -> needs QA dispatch              0  lead -> quality-mgr
  QA FAIL -> fix ready, needs dispatch           0  lead -> dev
  Finding -> needs fix dispatch                  0  lead -> dev
  Minor finding (backlog)                        0  lead (schedule)
  All children closed -> close it                0  lead
  Other ready, no task                           0  lead
  Stack needs the stack writer                   0  lead (stack writer)
  Not ready (prerequisite open)                  0  -
[exit 0 · wall 0.4s]
```

This run wrote `.atm-bd/bead-queues/abd-phase-l.beads.json` (21,232 bytes) next to a `.gitignore` of `*`.

## bd sleeps past its timeout (cache present)

```
Bead queues · descendants of abd-phase-l · 2026-12-20T18:15:04Z · STALE: bead states as of 2026-12-20T18:14:51Z
host: load 49.1 on 18 cores (273%) · disk 1385.9 GB free of 3996 GB (35%)
ALERT bd unavailable: bd --readonly list --all -l phase-l --exclude-label anchor -n 0 --json: timed out after 20s: repair the source and retry `bd --readonly list --all -l phase-l --exclude-label anchor -n 0 --json`
stack: not checked (--stack reads it)

  queue                                      count  next actor
  In flight (ATM task open)                      0  assignee
  ATM task open, bead closed                     0  assignee (close task)
  Active task, assignee stopped (reminders unanswered)     0  lead -> re-engage assignee
  Claimed (in_progress), no ATM task             0  lead (verify)
  Plan review ready -> needs dispatch            0  lead -> quality-mgr
  Dev ready -> needs dispatch                    0  lead -> dev
  Dev complete -> needs QA dispatch              0  lead -> quality-mgr
  QA FAIL -> fix ready, needs dispatch           0  lead -> dev
  Finding -> needs fix dispatch                  0  lead -> dev
  Minor finding (backlog)                        0  lead (schedule)
  All children closed -> close it                0  lead
  Other ready, no task                           0  lead
  Stack needs the stack writer                   0  lead (stack writer)
  Not ready (prerequisite open)                  0  -
[exit 3 · wall 20.1s]
```

## atm fails (real bd, cache present)

The real bd took about 14 s here, with host load at 311%.

```
Bead queues · descendants of abd-phase-l · 2026-12-20T18:15:24Z
host: load 56.0 on 18 cores (311%) · disk 1385.0 GB free of 3996 GB (35%)
ALERT atm unavailable: atm task list --all --json --team atm-bd --as ab-lead: error: atm daemon unreachable: Connection refused (os error 61): repair the source and retry `atm task list --all --json --team atm-bd --as ab-lead`
stack: not checked (--stack reads it)

  queue                                      count  next actor
  In flight (ATM task open)                      ?  assignee
  ATM task open, bead closed                     ?  assignee (close task)
  Active task, assignee stopped (reminders unanswered)     ?  lead -> re-engage assignee
  Claimed (in_progress), no ATM task             0  lead (verify)
  Plan review ready -> needs dispatch            0  lead -> quality-mgr
  Dev ready -> needs dispatch                    0  lead -> dev
  Dev complete -> needs QA dispatch              0  lead -> quality-mgr
  QA FAIL -> fix ready, needs dispatch           0  lead -> dev
  Finding -> needs fix dispatch                  0  lead -> dev
  Minor finding (backlog)                        0  lead (schedule)
  All children closed -> close it                0  lead
  Other ready, no task                           0  lead
  Stack needs the stack writer                   0  lead (stack writer)
  Not ready (prerequisite open)                  0  -
[exit 3 · wall 14.5s]
```

## bd times out and atm fails together (cache present, first lines)

```
Bead queues · descendants of abd-phase-l · 2026-12-20T18:15:39Z · STALE: bead states as of 2026-12-20T18:15:24Z
host: load 56.8 on 18 cores (315%) · disk 1384.4 GB free of 3996 GB (35%)
ALERT bd unavailable: bd --readonly list --all -l phase-l --exclude-label anchor -n 0 --json: timed out after 20s: repair the source and retry `bd --readonly list --all -l phase-l --exclude-label anchor -n 0 --json`
ALERT atm unavailable: atm task list --all --json --team atm-bd --as ab-lead: error: atm daemon unreachable: Connection refused (os error 61): repair the source and retry `atm task list --all --json --team atm-bd --as ab-lead`
stack: not checked (--stack reads it)

  queue                                      count  next actor
  In flight (ATM task open)                      ?  assignee
```

## bd connection refused, no cache (the cache file was deleted first)

```
Bead queues · descendants of abd-phase-l · 2026-12-20T18:16:04Z · NO bead states (no cache)
host: load 49.0 on 18 cores (272%) · disk 1383.7 GB free of 3996 GB (35%)
ALERT bd unavailable: bd --readonly list --all -l phase-l --exclude-label anchor -n 0 --json: Error: failed to connect to dolt server at 127.0.0.1:3307: dial tcp 127.0.0.1:3307: connect: connection refused: repair the source and retry `bd --readonly list --all -l phase-l --exclude-label anchor -n 0 --json`
stack: not checked (--stack reads it)

  queue                                      count  next actor
  In flight (ATM task open)                      0  assignee
  ATM task open, bead closed                     ?  assignee (close task)
  Active task, assignee stopped (reminders unanswered)     0  lead -> re-engage assignee
  Claimed (in_progress), no ATM task             ?  lead (verify)
  Plan review ready -> needs dispatch            ?  lead -> quality-mgr
  Dev ready -> needs dispatch                    ?  lead -> dev
  Dev complete -> needs QA dispatch              ?  lead -> quality-mgr
  QA FAIL -> fix ready, needs dispatch           ?  lead -> dev
  Finding -> needs fix dispatch                  ?  lead -> dev
  Minor finding (backlog)                        ?  lead (schedule)
  All children closed -> close it                ?  lead
  Other ready, no task                           ?  lead
  Stack needs the stack writer                   ?  lead (stack writer)
  Not ready (prerequisite open)                  ?  -
[exit 3 · wall 0.3s]
```

## bd and atm both refused, no cache, `--json` (nothing usable)

```
{
 "schema": "atm-bd-orchestration/bead-queues/v1",
 "generated_at": "2026-12-20T18:16:05Z",
 "root": "abd-phase-l",
 "integration_branch": "integrate/phase-l",
 "stack": "not checked (--stack reads it)",
 "stale_as_of": "unknown",
 "unknown_queues": [
  "claimed_no_task",
  "container_closable",
  "in_flight",
  "minor_backlog",
  "needs_dev",
  "needs_finding_fix",
  "needs_fix",
  "needs_plan_review",
  "needs_qa",
  "not_ready",
  "ready_other",
  "stack_incoherent",
  "task_bead_closed",
  "task_stalled"
 ],
 "unavailable": [
  {
   "source": "bd",
   "error": "bd --readonly list --all -l phase-l --exclude-label anchor -n 0 --json: Error: failed to connect to dolt server at 127.0.0.1:3307: dial tcp 127.0.0.1:3307: connect: connection refused",
   "fix": "repair the source and retry `bd --readonly list --all -l phase-l --exclude-label anchor -n 0 --json`"
  },
  {
   "source": "atm",
   "error": "atm task list --all --json --team atm-bd --as ab-lead: error: atm daemon unreachable: Connection refused (os error 61)",
   "fix": "repair the source and retry `atm task list --all --json --team atm-bd --as ab-lead`"
  }
 ],
 "rows": []
}
[exit 2 · wall 0.0s]
```

## Notes

- The disk figure shows once because the repository and `~/.beads/shared-server` (bd's shared dolt server data)
  are on the same device. A second device would print a `disk dolt` part.
- The line budget is over: non-test Python is 8,511 lines against a budget of 8,394 (+118 in queues.py).
