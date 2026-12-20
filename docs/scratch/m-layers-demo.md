# m-layers demo: stack_layers.discover + render against the real repo

Run 2026-12-20, read-only git, against `/Users/randlee/github/atm-bd` (no fetch). Base = `git merge-base origin/develop <trunk>`
(no phase root base was read). Timings are wall times of each `command.run` call; `merge-base --is-ancestor` calls are
memoized per sha pair and identical shas are skipped.

Repo state at run time: `integrate/phase-l` = c4f02496 (already an ancestor of origin/develop, so it has no own commits after
that base); `integrate/phase-m` = 145cfd6d = origin/develop (no commits yet). Both trunks therefore hit the
"no own commits -> trunk head" fallback, which is the finding below.

### integrate/phase-l (base c4f024967cc3c2a1b170e8d7c337be085bef0d7c)
```
stack: 1 layers on integrate/phase-l (git) · 11 issues
  1 sprint/l-1-reminder-key      pushed      /Users/randlee/github/atm-bd-worktrees/sprint/l-1-reminder-key
  ^ develop fork off sprint/l-1-reminder-key
  ^ integrate/phase-m fork off sprint/l-1-reminder-key
  ^ main fork off sprint/l-1-reminder-key
  ^ pre/l-rc fork off sprint/l-1-reminder-key
  ^ release-prep/0.26.3 fork off sprint/l-1-reminder-key
  ^ release/v0.26.3 fork off sprint/l-1-reminder-key
  ^ reports/phase-l fork off sprint/l-1-reminder-key
  ^ scratch/m-collectors fork off sprint/l-1-reminder-key
  ^ scratch/m-layers fork off sprint/l-1-reminder-key
  ^ scratch/m-status fork off sprint/l-1-reminder-key
  ^ sprint/m-1-closed-phase fork off sprint/l-1-reminder-key
  ! develop needs rebase onto sprint/l-1-reminder-key (fork off sprint/l-1-reminder-key)
  ! integrate/phase-m needs rebase onto sprint/l-1-reminder-key (fork off sprint/l-1-reminder-key)
  ! main needs rebase onto sprint/l-1-reminder-key (fork off sprint/l-1-reminder-key)
  ! pre/l-rc needs rebase onto sprint/l-1-reminder-key (fork off sprint/l-1-reminder-key)
  ! release-prep/0.26.3 needs rebase onto sprint/l-1-reminder-key (fork off sprint/l-1-reminder-key)
  ! release/v0.26.3 needs rebase onto sprint/l-1-reminder-key (fork off sprint/l-1-reminder-key)
  ! reports/phase-l needs rebase onto sprint/l-1-reminder-key (fork off sprint/l-1-reminder-key)
  ! scratch/m-collectors needs rebase onto sprint/l-1-reminder-key (fork off sprint/l-1-reminder-key)
  ! scratch/m-layers needs rebase onto sprint/l-1-reminder-key (fork off sprint/l-1-reminder-key)
  ! scratch/m-status needs rebase onto sprint/l-1-reminder-key (fork off sprint/l-1-reminder-key)
  ! sprint/m-1-closed-phase needs rebase onto sprint/l-1-reminder-key (fork off sprint/l-1-reminder-key)
```
Commands (35, total 1287 ms):
```
    13 ms  git rev-list --first-parent --reverse c4f024967cc3c2a1b170e8d7c337be085bef0d7c..integrate/phase-l
    20 ms  git rev-parse integrate/phase-l
    84 ms  git for-each-ref --contains c4f024967cc3c2a1b170e8d7c337be085bef0d7c --no-merged integrate/phase-l --format=%(refname)%09%(objectname)%09%(upstream:short)%09%(upstream:track) refs/heads refs/remotes/origin
    47 ms  git merge-base --is-ancestor 811936c95440815a2c2126bd7c6358856625c498 145cfd6da50097f743e48bb189082a2bdb25abfd
    12 ms  git merge-base --is-ancestor d4fe0ee23fb15edf51dc94173384ff3b206565c4 145cfd6da50097f743e48bb189082a2bdb25abfd
    10 ms  git merge-base --is-ancestor 7c7fce1c1db6cc186967d0b6e9441e1ad594c698 145cfd6da50097f743e48bb189082a2bdb25abfd
    11 ms  git merge-base --is-ancestor 7055d9f3913ab99f6f3febec8281aa55e49bc471 145cfd6da50097f743e48bb189082a2bdb25abfd
    34 ms  git merge-base --is-ancestor be989af85b3e4758dca3eb83ff202d3dbc39daf8 145cfd6da50097f743e48bb189082a2bdb25abfd
    79 ms  git merge-base --is-ancestor 145cfd6da50097f743e48bb189082a2bdb25abfd 811936c95440815a2c2126bd7c6358856625c498
    23 ms  git merge-base --is-ancestor d4fe0ee23fb15edf51dc94173384ff3b206565c4 811936c95440815a2c2126bd7c6358856625c498
    20 ms  git merge-base --is-ancestor 7c7fce1c1db6cc186967d0b6e9441e1ad594c698 811936c95440815a2c2126bd7c6358856625c498
     9 ms  git merge-base --is-ancestor 7055d9f3913ab99f6f3febec8281aa55e49bc471 811936c95440815a2c2126bd7c6358856625c498
     9 ms  git merge-base --is-ancestor be989af85b3e4758dca3eb83ff202d3dbc39daf8 811936c95440815a2c2126bd7c6358856625c498
     9 ms  git merge-base --is-ancestor 145cfd6da50097f743e48bb189082a2bdb25abfd d4fe0ee23fb15edf51dc94173384ff3b206565c4
    10 ms  git merge-base --is-ancestor 811936c95440815a2c2126bd7c6358856625c498 d4fe0ee23fb15edf51dc94173384ff3b206565c4
    14 ms  git merge-base --is-ancestor 7c7fce1c1db6cc186967d0b6e9441e1ad594c698 d4fe0ee23fb15edf51dc94173384ff3b206565c4
    49 ms  git merge-base --is-ancestor 7055d9f3913ab99f6f3febec8281aa55e49bc471 d4fe0ee23fb15edf51dc94173384ff3b206565c4
    71 ms  git merge-base --is-ancestor be989af85b3e4758dca3eb83ff202d3dbc39daf8 d4fe0ee23fb15edf51dc94173384ff3b206565c4
    31 ms  git merge-base --is-ancestor 145cfd6da50097f743e48bb189082a2bdb25abfd 7c7fce1c1db6cc186967d0b6e9441e1ad594c698
    14 ms  git merge-base --is-ancestor 811936c95440815a2c2126bd7c6358856625c498 7c7fce1c1db6cc186967d0b6e9441e1ad594c698
    16 ms  git merge-base --is-ancestor d4fe0ee23fb15edf51dc94173384ff3b206565c4 7c7fce1c1db6cc186967d0b6e9441e1ad594c698
    47 ms  git merge-base --is-ancestor 7055d9f3913ab99f6f3febec8281aa55e49bc471 7c7fce1c1db6cc186967d0b6e9441e1ad594c698
    22 ms  git merge-base --is-ancestor be989af85b3e4758dca3eb83ff202d3dbc39daf8 7c7fce1c1db6cc186967d0b6e9441e1ad594c698
    47 ms  git merge-base --is-ancestor 145cfd6da50097f743e48bb189082a2bdb25abfd 7055d9f3913ab99f6f3febec8281aa55e49bc471
    28 ms  git merge-base --is-ancestor 811936c95440815a2c2126bd7c6358856625c498 7055d9f3913ab99f6f3febec8281aa55e49bc471
    46 ms  git merge-base --is-ancestor d4fe0ee23fb15edf51dc94173384ff3b206565c4 7055d9f3913ab99f6f3febec8281aa55e49bc471
    66 ms  git merge-base --is-ancestor 7c7fce1c1db6cc186967d0b6e9441e1ad594c698 7055d9f3913ab99f6f3febec8281aa55e49bc471
    26 ms  git merge-base --is-ancestor be989af85b3e4758dca3eb83ff202d3dbc39daf8 7055d9f3913ab99f6f3febec8281aa55e49bc471
    22 ms  git merge-base --is-ancestor 145cfd6da50097f743e48bb189082a2bdb25abfd be989af85b3e4758dca3eb83ff202d3dbc39daf8
    35 ms  git merge-base --is-ancestor 811936c95440815a2c2126bd7c6358856625c498 be989af85b3e4758dca3eb83ff202d3dbc39daf8
    26 ms  git merge-base --is-ancestor d4fe0ee23fb15edf51dc94173384ff3b206565c4 be989af85b3e4758dca3eb83ff202d3dbc39daf8
    17 ms  git merge-base --is-ancestor 7c7fce1c1db6cc186967d0b6e9441e1ad594c698 be989af85b3e4758dca3eb83ff202d3dbc39daf8
    14 ms  git merge-base --is-ancestor 7055d9f3913ab99f6f3febec8281aa55e49bc471 be989af85b3e4758dca3eb83ff202d3dbc39daf8
    18 ms  git merge-base --is-ancestor c4f024967cc3c2a1b170e8d7c337be085bef0d7c be989af85b3e4758dca3eb83ff202d3dbc39daf8
   286 ms  git worktree list --porcelain
```

### integrate/phase-m (base 145cfd6da50097f743e48bb189082a2bdb25abfd)
```
stack: 1 layers on integrate/phase-m (git) · 0 issues
  1 main                         remote-only -
```
Commands (5, total 316 ms):
```
    17 ms  git rev-list --first-parent --reverse 145cfd6da50097f743e48bb189082a2bdb25abfd..integrate/phase-m
    20 ms  git rev-parse integrate/phase-m
    26 ms  git for-each-ref --contains 145cfd6da50097f743e48bb189082a2bdb25abfd --no-merged integrate/phase-m --format=%(refname)%09%(objectname)%09%(upstream:short)%09%(upstream:track) refs/heads refs/remotes/origin
    13 ms  git merge-base --is-ancestor 145cfd6da50097f743e48bb189082a2bdb25abfd 811936c95440815a2c2126bd7c6358856625c498
   239 ms  git worktree list --porcelain
```

## Findings

- The fallback (phase_first = trunk head when the trunk has no own commits) is unsafe once the trunk head is shared with
  develop/main: every later branch contains it, so phase-l lists develop, main, release and scratch branches as forks, and
  phase-m lists origin/main as its single layer. A trunk with no own commits should report zero layers unless a recorded
  base distinct from the trunk head is given; the recorded phase-root base (not merge-base with develop) is required for a
  landed phase.
- With real own commits the cost is 3 git calls + ~(unique shas)^2 is-ancestor calls (~20 ms each) + one worktree list
  (~250 ms, the slowest call); phase-m's normal case took 5 calls / ~0.3 s.
