# atm-bd queues and readiness: requirements stated by Rand (2026-12-20)

Only what Rand stated. Proposals are not included; open points are listed as open.

## Readiness
1. `bd ready` is the source of truth for readiness. There is no other source of truth.
2. atm-bd has one place in its library with the best readiness calculation, using data from the phase only (no bd data outside the phase). A blocked parent is the first check: it blocks all of its children.
3. No other code calculates readiness on its own. Today there are four such places: three in atm-bd (`cron_collect.ready_beads`, the inline copy in `close_parents`, the `queues.py` sprint rules) and one in hexide-bd (`hexide_checks.py:46-57`).

## Timeouts
4. A timeout or failure in a cron or hook script is not acceptable. A hook's budget is under 2 seconds.
5. `bd ready` commonly takes 20-30 seconds under normal dev load.
6. Every bd query uses filters, so the whole beads database (about 1 GB) is never queried.

## atm-bd queues
7. The phase lead runs queues every 10-15 minutes, ideally on cron.
8. `atm-bd queues --timeout <seconds>`, default 30. queues still works when one or both bd calls time out.
9. queues may make 2 bd calls, as long as a timeout is handled for both.
10. Its sources are collectors, and they run in parallel. The non-bd collectors (atm, git, github, host) are agreed.
11. The host line (CPU load, free disk) prints on every run. A bd timeout alert prints next to it. The cause (CPU load) is recorded in code comments for future agents, not in the report.
12. The github collector runs only in GitHub mode; `gh stack` does not work for repositories not hosted on GitHub. Stack layers are found from git: the branches that have the phase integration branch in their history, plus whether each one is pushed to the remote. Layers are not found by name prefix, and not by scanning every worktree. A profile may give hints only; requiring queues configuration from each profile is discouraged.
13. A closed phase displays "phase <x> is closed" plus useful information from the phase. Historical (closed) phases display the same information as open ones: queues works on a closed phase, for example to look at a phase that was just completed and verify it was not closed prematurely.
14. The cache file is `.atm-bd/bead-queues/phase-<phase>.beads.json`, one per phase. It is overwritten on every successful read (never edited) and includes the state information.
15. This is not a third beads-cache implementation; the beads-cache projects are the long-term answer.

## Open (not agreed)
A. What exactly the bd collector writes to the cache, and when, when one of the two bd calls succeeds and the other times out.
B. How queues runs on cron, given rule 4 and rule 5.

## Settled later (Rand, 2026-12-20 to 12-22)
16. Open point A, as Rand's table (rows = bd list, readiness = bd ready; only `bd list` rows are cached, as {rows, read_at}; `bd ready` is never cached):
    | bd list | bd ready | rows from | readiness from | cache file |
    |---|---|---|---|---|
    | ok | ok | fresh | bd | written |
    | ok | timeout | fresh | computed from the rows (rule 2), marked computed | written |
    | timeout | ok | the cache file, marked stale | bd | unchanged |
    | timeout | timeout | the cache file, marked stale | computed from the cached rows, marked computed | unchanged |
17. The caller sets the deadline (a hook has 2.5 s, cron 30 s); each bd call gets the time left, never more than `--timeout`; a call with no time left is not run and counts as timed out.
18. #609 (verbatim): "the 'atm-bd queues' is required to always return an actionable result. if bd timeout occurs, the known results must be shown and a reasonable message displayed." Exit codes: 0 every source answered, 3 a partial report was printed, 2 nothing usable.
19. The phase root is checked with `bd show <root>`: ok, missing (no such bead), unlabeled (the bead lacks the phase label), or undetermined (no answer in time); a missing or unlabeled root is reported with its fix.
20. Every automated bd read (queues, cron, hooks) goes through the one bd collector, so cron and hooks keep the cache file current (Rand: "it is important that cron and hooks update cached bd").
21. git reads the phase start commit from the cache file when one exists, so git does not wait for bd.
22. (Rand, 2026-12-22) The cache file is written atomically (temp file, then rename); 'stale' is never written to it. When bd list fails, the bd collector returns the cached rows with their age in seconds (now minus the file's read_at) as `stale`; when bd list succeeds, `stale` is omitted (None) and queues prints no STALE line. queues prints the age compactly, e.g. `STALE 5m: bead rows as of <read_at> (bd list failed)`.
