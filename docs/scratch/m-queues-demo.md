# atm-bd queues demo (stack/m-wire)

Real output of `uv run --frozen atm-bd queues ...` run from the stack/m-wire worktree on 2026-12-20, verbatim with its
exit code. The stub cases put `tests/python/support/bin` first on PATH (stub `bd` and `atm`) and replay the recorded
phase-l reply (`tests/fixtures/bd-stub/phase-l.json`); a hang is a stub blocked on a named pipe nobody writes, ended
only by the `--timeout 3` deadline killing its process group. The last four cases use the real bd. Each command ran
with BD_STUB_PIPE, BD_STUB_PIDS and BD_STUB_FIXTURE set; they are left out of the echoed command line.

Exit codes: 0 complete, 3 partial (known sections shown with the alert), 2 nothing usable or a missing/unlabeled root.

## Stubbed bd, cache file present

### dolt drop on bd list (#609), cache file present

```
$ PATH=<stub bin>:$PATH BD_STUB_LIST=dolt-drop atm-bd queues --phase l --timeout 3
Bead queues · descendants of abd-phase-l · 2026-12-21T00:15:47Z
STALE: rows as of 2026-12-21T00:15:26+00:00
phase l is closed (closed 2026-12-20T12:53:03Z)
title: Phase l (hotfix): queues reminder storm (#602)
close reason: phase l complete: #605 d973fd4d, report #606
host: load 4.5 on 18 cores (25%) · disk 1140.8 GB free of 3996 GB (29%)
  ! bd: bd --readonly list --all -l phase-l --exclude-label anchor -n 0 --json: command_failed Error: failed to open database: failed to check if database "sc-compose" exists on server 127.0.0.1:3308: invalid connection: bd did not answer in time: check the dolt server (bd doctor) and host load, then rerun
stack: 1 layers on origin/integrate/phase-l (landed at d973fd4d, git) · 1 merged · 1 issue
  1 pre/l-rc                     pushed      /Users/randlee/github/atm-bd-worktrees/pre-l
  = sprint/l-1-reminder-key      merged      /Users/randlee/github/atm-bd-worktrees/sprint/l-1-reminder-key
  ! pre/l-rc has phase commits that never landed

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
  Stack needs the stack writer                   1  lead (stack writer)
  Not ready (prerequisite open)                  0  -

== Stack needs the stack writer (1)
  stack:origin/integrate/phase-l               -               -  pre/l-rc has phase commits that never landed
exit 3
```

### bd list hangs, cache file present

```
$ PATH=<stub bin>:$PATH BD_STUB_LIST=hang atm-bd queues --phase l --timeout 3
Bead queues · descendants of abd-phase-l · 2026-12-21T00:15:48Z
STALE: rows as of 2026-12-21T00:15:26+00:00
phase l is closed (closed 2026-12-20T12:53:03Z)
title: Phase l (hotfix): queues reminder storm (#602)
close reason: phase l complete: #605 d973fd4d, report #606
host: load 4.6 on 18 cores (25%) · disk 1140.8 GB free of 3996 GB (29%)
  ! bd: bd --readonly list --all -l phase-l --exclude-label anchor -n 0 --json: timeout: bd did not answer in time: check the dolt server (bd doctor) and host load, then rerun
stack: 1 layers on origin/integrate/phase-l (landed at d973fd4d, git) · 1 merged · 1 issue
  1 pre/l-rc                     pushed      /Users/randlee/github/atm-bd-worktrees/pre-l
  = sprint/l-1-reminder-key      merged      /Users/randlee/github/atm-bd-worktrees/sprint/l-1-reminder-key
  ! pre/l-rc has phase commits that never landed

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
  Stack needs the stack writer                   1  lead (stack writer)
  Not ready (prerequisite open)                  0  -

== Stack needs the stack writer (1)
  stack:origin/integrate/phase-l               -               -  pre/l-rc has phase commits that never landed
exit 3
```

### bd ready hangs, cache file present

```
$ PATH=<stub bin>:$PATH BD_STUB_READY=hang atm-bd queues --phase l --timeout 3
Bead queues · descendants of abd-phase-l · 2026-12-21T00:15:51Z
ready: computed (bd ready timed out)
phase l is closed (closed 2026-12-20T12:53:03Z)
title: Phase l (hotfix): queues reminder storm (#602)
close reason: phase l complete: #605 d973fd4d, report #606
host: load 4.6 on 18 cores (25%) · disk 1140.8 GB free of 3996 GB (29%)
  ! bd: bd --readonly ready -l phase-l --exclude-label anchor -n 0 --json: timeout: bd did not answer in time: check the dolt server (bd doctor) and host load, then rerun
stack: 1 layers on origin/integrate/phase-l (landed at d973fd4d, git) · 1 merged · 1 issue
  1 pre/l-rc                     pushed      /Users/randlee/github/atm-bd-worktrees/pre-l
  = sprint/l-1-reminder-key      merged      /Users/randlee/github/atm-bd-worktrees/sprint/l-1-reminder-key
  ! pre/l-rc has phase commits that never landed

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
  Stack needs the stack writer                   1  lead (stack writer)
  Not ready (prerequisite open)                  0  -

== Stack needs the stack writer (1)
  stack:origin/integrate/phase-l               -               -  pre/l-rc has phase commits that never landed
exit 3
```

### bd list and bd ready hang, cache file present

```
$ PATH=<stub bin>:$PATH BD_STUB_LIST=hang BD_STUB_READY=hang atm-bd queues --phase l --timeout 3
Bead queues · descendants of abd-phase-l · 2026-12-21T00:15:54Z
STALE: rows as of 2026-12-21T00:15:51+00:00
ready: computed (bd ready timed out)
phase l is closed (closed 2026-12-20T12:53:03Z)
title: Phase l (hotfix): queues reminder storm (#602)
close reason: phase l complete: #605 d973fd4d, report #606
host: load 6.1 on 18 cores (34%) · disk 1140.8 GB free of 3996 GB (29%)
  ! bd: bd --readonly list --all -l phase-l --exclude-label anchor -n 0 --json: timeout: bd did not answer in time: check the dolt server (bd doctor) and host load, then rerun
  ! bd: bd --readonly ready -l phase-l --exclude-label anchor -n 0 --json: timeout: bd did not answer in time: check the dolt server (bd doctor) and host load, then rerun
stack: 1 layers on origin/integrate/phase-l (landed at d973fd4d, git) · 1 merged · 1 issue
  1 pre/l-rc                     pushed      /Users/randlee/github/atm-bd-worktrees/pre-l
  = sprint/l-1-reminder-key      merged      /Users/randlee/github/atm-bd-worktrees/sprint/l-1-reminder-key
  ! pre/l-rc has phase commits that never landed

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
  Stack needs the stack writer                   1  lead (stack writer)
  Not ready (prerequisite open)                  0  -

== Stack needs the stack writer (1)
  stack:origin/integrate/phase-l               -               -  pre/l-rc has phase commits that never landed
exit 3
```

## Stubbed bd, no cache file

### dolt drop on bd list (#609), no cache file

```
$ PATH=<stub bin>:$PATH BD_STUB_LIST=dolt-drop atm-bd queues --phase l --timeout 3
Bead queues · descendants of abd-phase-l · 2026-12-21T00:16:05Z
host: load 5.8 on 18 cores (32%) · disk 1140.4 GB free of 3996 GB (29%)
  ! bd: bd --readonly list --all -l phase-l --exclude-label anchor -n 0 --json: command_failed Error: failed to open database: failed to check if database "sc-compose" exists on server 127.0.0.1:3308: invalid connection: bd did not answer in time: check the dolt server (bd doctor) and host load, then rerun
stack: 0 layers on origin/integrate/phase-l (landed at d973fd4d, git) · 3 merged · 2 issues
  ^ pre/k-rc                     pushed      fork off origin/integrate/phase-l
  ^ pre/l-rc                     pushed      fork off origin/integrate/phase-l
  = integrate/phase-k            merged      /Users/randlee/github/atm-bd-worktrees/integrate/phase-k
  = sprint/k-1-reminder-timeout  merged      /Users/randlee/github/atm-bd-worktrees/sprint/k-1-reminder-timeout
  = sprint/l-1-reminder-key      merged      /Users/randlee/github/atm-bd-worktrees/sprint/l-1-reminder-key
  ! pre/k-rc has phase commits that never landed
  ! pre/l-rc has phase commits that never landed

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
  Stack needs the stack writer                   1  lead (stack writer)
  Not ready (prerequisite open)                  ?  -

== Stack needs the stack writer (1)
  stack:origin/integrate/phase-l               -               -  pre/k-rc has phase commits that never landed; pre/l-rc has phase comm…
exit 3
```

### bd list hangs, no cache file

```
$ PATH=<stub bin>:$PATH BD_STUB_LIST=hang atm-bd queues --phase l --timeout 3
Bead queues · descendants of abd-phase-l · 2026-12-21T00:16:05Z
host: load 5.8 on 18 cores (32%) · disk 1140.4 GB free of 3996 GB (29%)
  ! bd: bd --readonly list --all -l phase-l --exclude-label anchor -n 0 --json: timeout: bd did not answer in time: check the dolt server (bd doctor) and host load, then rerun
stack: 0 layers on origin/integrate/phase-l (landed at d973fd4d, git) · 3 merged · 2 issues
  ^ pre/k-rc                     pushed      fork off origin/integrate/phase-l
  ^ pre/l-rc                     pushed      fork off origin/integrate/phase-l
  = integrate/phase-k            merged      /Users/randlee/github/atm-bd-worktrees/integrate/phase-k
  = sprint/k-1-reminder-timeout  merged      /Users/randlee/github/atm-bd-worktrees/sprint/k-1-reminder-timeout
  = sprint/l-1-reminder-key      merged      /Users/randlee/github/atm-bd-worktrees/sprint/l-1-reminder-key
  ! pre/k-rc has phase commits that never landed
  ! pre/l-rc has phase commits that never landed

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
  Stack needs the stack writer                   1  lead (stack writer)
  Not ready (prerequisite open)                  ?  -

== Stack needs the stack writer (1)
  stack:origin/integrate/phase-l               -               -  pre/k-rc has phase commits that never landed; pre/l-rc has phase comm…
exit 3
```

### bd list and bd ready hang, no cache file

```
$ PATH=<stub bin>:$PATH BD_STUB_LIST=hang BD_STUB_READY=hang atm-bd queues --phase l --timeout 3
Bead queues · descendants of abd-phase-l · 2026-12-21T00:16:08Z
host: load 5.7 on 18 cores (31%) · disk 1140.4 GB free of 3996 GB (29%)
  ! bd: bd --readonly list --all -l phase-l --exclude-label anchor -n 0 --json: timeout: bd did not answer in time: check the dolt server (bd doctor) and host load, then rerun
  ! bd: bd --readonly ready -l phase-l --exclude-label anchor -n 0 --json: timeout: bd did not answer in time: check the dolt server (bd doctor) and host load, then rerun
stack: 0 layers on origin/integrate/phase-l (landed at d973fd4d, git) · 3 merged · 2 issues
  ^ pre/k-rc                     pushed      fork off origin/integrate/phase-l
  ^ pre/l-rc                     pushed      fork off origin/integrate/phase-l
  = integrate/phase-k            merged      /Users/randlee/github/atm-bd-worktrees/integrate/phase-k
  = sprint/k-1-reminder-timeout  merged      /Users/randlee/github/atm-bd-worktrees/sprint/k-1-reminder-timeout
  = sprint/l-1-reminder-key      merged      /Users/randlee/github/atm-bd-worktrees/sprint/l-1-reminder-key
  ! pre/k-rc has phase commits that never landed
  ! pre/l-rc has phase commits that never landed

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
  Stack needs the stack writer                   1  lead (stack writer)
  Not ready (prerequisite open)                  ?  -

== Stack needs the stack writer (1)
  stack:origin/integrate/phase-l               -               -  pre/k-rc has phase commits that never landed; pre/l-rc has phase comm…
exit 3
```

### bd ready hangs, no cache file (list writes it)

```
$ PATH=<stub bin>:$PATH BD_STUB_READY=hang atm-bd queues --phase l --timeout 3
Bead queues · descendants of abd-phase-l · 2026-12-21T00:16:12Z
ready: computed (bd ready timed out)
phase l is closed (closed 2026-12-20T12:53:03Z)
title: Phase l (hotfix): queues reminder storm (#602)
close reason: phase l complete: #605 d973fd4d, report #606
host: load 5.7 on 18 cores (31%) · disk 1140.4 GB free of 3996 GB (29%)
  ! bd: bd --readonly ready -l phase-l --exclude-label anchor -n 0 --json: timeout: bd did not answer in time: check the dolt server (bd doctor) and host load, then rerun
stack: 1 layers on origin/integrate/phase-l (landed at d973fd4d, git) · 1 merged · 1 issue
  1 pre/l-rc                     pushed      /Users/randlee/github/atm-bd-worktrees/pre-l
  = sprint/l-1-reminder-key      merged      /Users/randlee/github/atm-bd-worktrees/sprint/l-1-reminder-key
  ! pre/l-rc has phase commits that never landed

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
  Stack needs the stack writer                   1  lead (stack writer)
  Not ready (prerequisite open)                  0  -

== Stack needs the stack writer (1)
  stack:origin/integrate/phase-l               -               -  pre/l-rc has phase commits that never landed
exit 3
```

### atm refused

```
$ PATH=<stub bin>:$PATH ATM_STUB=refused atm-bd queues --phase l --timeout 3
Bead queues · descendants of abd-phase-l · 2026-12-21T00:16:15Z
phase l is closed (closed 2026-12-20T12:53:03Z)
title: Phase l (hotfix): queues reminder storm (#602)
close reason: phase l complete: #605 d973fd4d, report #606
host: load 5.5 on 18 cores (30%) · disk 1140.4 GB free of 3996 GB (29%)
  ! atm: atm task list --all --json --team atm-bd --as ab-lead: command_failed atm: refused: team not available: run atm doctor, then rerun `atm task list --all --json --team atm-bd --as ab-lead`
stack: 1 layers on origin/integrate/phase-l (landed at d973fd4d, git) · 1 merged · 1 issue
  1 pre/l-rc                     pushed      /Users/randlee/github/atm-bd-worktrees/pre-l
  = sprint/l-1-reminder-key      merged      /Users/randlee/github/atm-bd-worktrees/sprint/l-1-reminder-key
  ! pre/l-rc has phase commits that never landed

  queue                                      count  next actor
  In flight (ATM task open)                      ?  assignee
  ATM task open, bead closed                     ?  assignee (close task)
  Active task, assignee stopped (reminders unanswered)     ?  lead -> re-engage assignee
  Claimed (in_progress), no ATM task             ?  lead (verify)
  Plan review ready -> needs dispatch            0  lead -> quality-mgr
  Dev ready -> needs dispatch                    0  lead -> dev
  Dev complete -> needs QA dispatch              0  lead -> quality-mgr
  QA FAIL -> fix ready, needs dispatch           0  lead -> dev
  Finding -> needs fix dispatch                  0  lead -> dev
  Minor finding (backlog)                        0  lead (schedule)
  All children closed -> close it                0  lead
  Other ready, no task                           0  lead
  Stack needs the stack writer                   1  lead (stack writer)
  Not ready (prerequisite open)                  0  -

== Stack needs the stack writer (1)
  stack:origin/integrate/phase-l               -               -  pre/l-rc has phase commits that never landed
exit 3
```

## Real bd

### real bd, phase l

```
$  atm-bd queues --phase l
Bead queues · descendants of abd-phase-l · 2026-12-21T00:16:18Z
phase l is closed (closed 2026-12-20T12:53:03Z)
title: Phase l (hotfix): queues reminder storm (#602)
close reason: phase l complete: #605 d973fd4d, report #606
host: load 5.4 on 18 cores (30%) · disk 1140.4 GB free of 3996 GB (29%)
stack: 1 layers on origin/integrate/phase-l (landed at d973fd4d, git) · 1 merged · 1 issue
  1 pre/l-rc                     pushed      /Users/randlee/github/atm-bd-worktrees/pre-l
  = sprint/l-1-reminder-key      merged      /Users/randlee/github/atm-bd-worktrees/sprint/l-1-reminder-key
  ! pre/l-rc has phase commits that never landed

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
  Stack needs the stack writer                   1  lead (stack writer)
  Not ready (prerequisite open)                  0  -

== Stack needs the stack writer (1)
  stack:origin/integrate/phase-l               -               -  pre/l-rc has phase commits that never landed
exit 0
```

### real bd, phase e

```
$  atm-bd queues --phase e
Bead queues · descendants of abd-phase-e · 2026-12-21T00:16:19Z
phase e is closed (closed 2026-12-20T00:27:25Z)
title: Phase e: P1 #540 plan folder comes from the phase file's plan
close reason: phase e complete: #564 merged 4d981005, report #565
host: load 5.4 on 18 cores (30%) · disk 1140.4 GB free of 3996 GB (29%)
stack: 0 layers on origin/integrate/phase-e (landed at 4d981005, git) · 13 merged · 3 issues
  ^ pre/e-55                     pushed      fork off origin/integrate/phase-e
  ^ scratch/single-root          pushed      fork off origin/integrate/phase-e
  ^ scratch/single-root-v2       pushed      fork off origin/integrate/phase-e
  = fix/e-land-forward           merged      /Users/randlee/github/atm-bd-worktrees/fix/e-land-forward
  = fix/e-q1-queues-profile      merged      /Users/randlee/github/atm-bd-worktrees/fix/e-q1-queues-profile
  = fix/e3-r1-restore            merged      /Users/randlee/github/atm-bd-worktrees/fix/e3-r1-restore
  = fix/e3-r2                    merged      /Users/randlee/github/atm-bd-worktrees/fix/e3-r2
  = fix/e3-r3-session-start      merged      /Users/randlee/github/atm-bd-worktrees/fix/e3-r3-session-start
  = fix/e3-r4-repo-root          merged      /Users/randlee/github/atm-bd-worktrees/fix/e3-r4-repo-root
  = fix/e3-r5-defaults           merged      /Users/randlee/github/atm-bd-worktrees/fix/e3-r5-defaults
  = fix/e5-r1                    merged      /Users/randlee/github/atm-bd-worktrees/fix/e5-r1
  = sprint/e-1-plan-location     merged      /Users/randlee/github/atm-bd-worktrees/sprint/e-1-plan-location
  = sprint/e-2-gate-from-develop merged      /Users/randlee/github/atm-bd-worktrees/sprint/e-2-gate-from-develop
  = sprint/e-3-no-refuse-on-start merged      /Users/randlee/github/atm-bd-worktrees/sprint/e-3-no-refuse-on-start
  = sprint/e-4-queues-phase-e    merged      /Users/randlee/github/atm-bd-worktrees/sprint/e-4-queues-phase-e
  = sprint/e-5-single-root       merged      /Users/randlee/github/atm-bd-worktrees/sprint/e-5-single-root
  ! pre/e-55 has phase commits that never landed
  ! scratch/single-root has phase commits that never landed
  ! scratch/single-root-v2 has phase commits that never landed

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
  Stack needs the stack writer                   1  lead (stack writer)
  Not ready (prerequisite open)                  0  -

== Stack needs the stack writer (1)
  stack:origin/integrate/phase-e               -               -  pre/e-55 has phase commits that never landed; scratch/single-root has…
exit 0
```

### real bd, phase k

```
$  atm-bd queues --phase k
Bead queues · descendants of abd-phase-k · 2026-12-21T00:16:19Z
phase k is closed (closed 2026-12-20T12:21:11Z)
title: Phase k (hotfix): queues reminder module needs TIMEOUT_MS (#599)
close reason: phase k complete: #601 17f77120, report #604
host: load 5.4 on 18 cores (30%) · disk 1140.4 GB free of 3996 GB (29%)
stack: 0 layers on origin/integrate/phase-k (landed at 17f77120, git) · 1 merged · 2 issues
  ^ pre/k-rc                     pushed      fork off origin/integrate/phase-k
  ^ pre/l-rc                     pushed      fork off origin/integrate/phase-k
  = sprint/k-1-reminder-timeout  merged      /Users/randlee/github/atm-bd-worktrees/sprint/k-1-reminder-timeout
  ! pre/k-rc has phase commits that never landed
  ! pre/l-rc has phase commits that never landed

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
  Stack needs the stack writer                   1  lead (stack writer)
  Not ready (prerequisite open)                  0  -

== Stack needs the stack writer (1)
  stack:origin/integrate/phase-k               -               -  pre/k-rc has phase commits that never landed; pre/l-rc has phase comm…
exit 0
```

### real bd, phase m

```
$  atm-bd queues --phase m
Bead queues · descendants of abd-phase-m · 2026-12-21T00:16:20Z
phase m has no root bead abd-phase-m: pour it, or restore it if it was removed
host: load 5.4 on 18 cores (30%) · disk 1140.4 GB free of 3996 GB (29%)
exit 2
```

