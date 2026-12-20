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
14. The cache file is `.atm-bd/bead-queues/<root>.beads.json`, one per phase. It is overwritten on every successful read (never edited) and includes the state information.
15. This is not a third beads-cache implementation; the beads-cache projects are the long-term answer.

## Open (not agreed)
A. What exactly the bd collector writes to the cache, and when, when one of the two bd calls succeeds and the other times out.
B. How queues runs on cron, given rule 4 and rule 5.
