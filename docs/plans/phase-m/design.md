# Phase m design: atm-bd queues under every failure, and one readiness function

## (b) One readiness function: `atm_bd/ready.py`, `ready_ids(rows, now) -> set[str]`

The only readiness calculation in atm-bd and in its consumers. `rows` is one `bd --readonly list -l phase-<x> --all --exclude-label anchor -n 0 --json` read: every bead in the phase, every status. Nothing outside the phase is read. The rules follow `bd ready` (beads `internal/storage/sqlbuild/ready.go`, `internal/types/types.go:1599`), cited line by line in the code, and are checked in this order:

1. **Ancestor first:** walk `parent` up the chain within the phase, memoized. A bead is not ready if any ancestor is blocked (by rules 2-3), has status `deferred`, or has `defer_until` in the future.
2. **Own blocking edges:** `blocks`, `conditional-blocks` and `waits-for`. An edge blocks while its target (in the phase) is not closed. For `waits-for`, the edge blocks while the target has any child that is not closed.
3. **Eligibility:** status `open`; `issue_type` not gate, molecule, merge-request or rig; not `pinned` or `ephemeral`.
4. **Known limit:** a blocker outside the phase is not in `rows`, so it is ignored, and `bd claim` refuses such a bead. This is the only difference from `bd ready`.

Callers: queues, cron dispatch (`cron_collect.ready_beads` is deleted), `close_parents` (inline copy deleted), and hexide's assign check (arch-hex deletes `hexide_checks.py:46-57` and imports this). Its tests use one fixture per rule, plus a parity check script (`atm-bd ready-check --phase x`, manual, not CI) that diffs `ready_ids` against live `bd ready -l phase-x`.

## (a) atm-bd queues

**Reads, all in parallel; each one fails alone:**
| source | call | budget |
|---|---|---|
| bd | 1 call: the phase read above (readiness comes from `ready_ids`, so there is no `bd ready` call) | 60 s (bd normally takes 20-30 s under dev load) |
| atm | `atm task list`, `atm cron list` | 10 s |
| git | `for-each-ref` (layers), `merge-base --is-ancestor` | 10 s |
| github | `gh api` pulls (GitHub mode only) | 20 s |
| host | `os.getloadavg`, `shutil.disk_usage` (in process) | none |

**bd cache:** `.atm-bd/bead-queues/phase-<phase>.beads.json` holds the rows plus `read_at`. It is rewritten whole (temp file, then rename) after each successful read and never read from in that case. It is used only when the bd read fails.

**Failure table** (every case prints the host line; every alert has its remedy):
| condition | output | exit |
|---|---|---|
| all OK | full table | 0 |
| bd slow, finishes inside 60 s | full table | 0 |
| bd timeout or error, cache present | table from cached rows; header `STALE: as of <read_at>`; alert next to the host line; ATM tasks overlaid live | 3 |
| bd timeout or error, no cache | ATM-backed queues (in flight, stalled) real; the others `?`; alert | 3 |
| atm down | bead queues real; ATM queues `?`; alert | 3 |
| bd and atm both down, no cache | header, host line, both alerts | 2 |
| git fails | stack `?`; alert | 3 |
| not a GitHub repo | git stack only; nothing reported as degraded | 0 |
| gh fails (GitHub mode) | git stack shown; PR facts `?`; alert | 3 |
| phase closed | closed summary (title, close reason, counts, stragglers) | 0 |
| root missing | "pour it, or restore it if it was removed" | 2 |
| root unlabeled | "bd update <root> --add-label phase-x" | 2 |
| phase file missing or invalid | the phase-file error with its fix | 2 |
| cache unwritable | report shown; alert "make <dir> writable" | 3 |
| cache corrupt | treated as no cache; alert | 3 |
| malformed source JSON | that source treated as failed | 3 |
| two queues runs at once | the atomic rename means each reads a whole file | 0 |
| `--json` | `rows` plus `unavailable[]`; never "no new rows" for an unread source | same |

A code comment at the bd fallback records that bd timeouts in practice come from host CPU load, which is why the host line sits next to the alert.
