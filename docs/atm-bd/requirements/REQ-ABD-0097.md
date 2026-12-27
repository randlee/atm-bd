# Requirement: Automated phase bead reads go through the bd collector

**Status:** Approved  
**Version:** 1.1.0  
**Created:** 2026-12-22  
**Last Updated:** 2026-12-22  
**Owner:** Rand Lee  

---

## REQ-ABD-0097: Automated phase bead reads go through the bd collector

**Status:** Approved  

### Requirement Statement

**MUST statements:**

- Every automated bd read, other than a close hook `bd show` of one bead, MUST run through the bd collector.
- After every successful phase-scoped bd list that atm-bd runs, atm-bd MUST atomically replace the phase bead cache file with that list's rows and read time, keeping the previous `cleared` ids when no successful `bd ready` ran with it.

### Rationale

The bd collector rewrites the phase's cache file after every successful `bd list`, so routing cron and hook reads through it keeps that file current (phase-m requirements, rule 20; Rand: "it is important that cron and hooks update cached bd"). The close hook's `bd show` of one bead stays exempt (REQ-ABL-0038).

Bd reads in commands an operator or agent runs by hand are outside this requirement: `atm-bd start`, `stop`, `cancel`, `plan-export`, `verify` (including the lite phase-end check) and the phase report. Those commands act on or report a final state and need fresh rows or a clear error, never cached stale rows; the cache exists for cron, hooks and `atm-bd queues`. Their successful phase-scoped bd lists still refresh the phase bead cache file, so a later cron or hook read that falls back to the cache sees the newest rows (Rand Lee, 22 Dec 2026: "we shouldn't be reading beads timeout or not w/ scripts that do NOT update the cache"; "if the agent call returns a bd listing, that should update the cache"). Every bd query, hand-run or automated, still carries a phase or bead filter (REQ-ABD-0099). Owner-approved narrowing of Rand Lee, 22 Dec 2026.

### Success Criteria

**Acceptance Criteria:**

- [ ] A test fails if any module other than `python/atm_bd/collectors/bd.py` and the hand-run modules (`cli.py`, `profile.py`, `phase_report.py`, `atm_bd_lite/__init__.py`, and the single-bead `bd show` in `route_owner`) constructs `Bd` or runs bd.
- [ ] Run cron for a phase with bd answering and observe that `.atm-bd/bead-queues/phase-<phase>.beads.json` has a new `read_at`.
- [ ] Run `atm-bd verify` for a phase with bd answering and an existing phase bead cache file; observe that the file was replaced by rename from a temp file, holds the listed rows and a new `read_at`, and keeps the previous `cleared` ids.

### Dependencies

**Related:**

- REQ-ABD-0099
- REQ-ABD-0096
- REQ-ABL-0038
- REQ-ABL-0044