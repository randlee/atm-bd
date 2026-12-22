# Requirement: The phase bead cache holds the last successful bd list

**Status:** Approved  
**Version:** 1.1.0  
**Created:** 2026-12-22  
**Last Updated:** 2026-12-22  
**Owner:** Rand Lee  

---

## REQ-ABD-0093: The phase bead cache holds the last successful bd list

**Status:** Approved  

### Requirement Statement

**MUST statements:**

- After every successful phase-scoped bd list, the bd collector MUST atomically replace the whole phase bead cache file with a JSON object `{rows, read_at}` holding the rows of that list and the time it was read.
- When the phase-scoped bd list fails, the bd collector MUST return the rows held in the phase bead cache file together with their stale age.

**MUST NOT statements:**

- The bd collector MUST NOT change the phase bead cache file except after a successful phase-scoped bd list.

### Rationale

`bd ready` commonly takes 20-30 seconds and a hook has under 2 seconds, so the bd collector must still report the phase's beads when a bd call times out (requirements rules 4, 5, 8). Rand's table (rule 16) settles what is cached: only the `bd list` rows, as {rows, read_at}; `bd ready` output is never cached, and the cache file is left unchanged whenever the list fails. Rule 14: the file is overwritten on every successful read, never edited. Rule 22: the write is atomic (temp file, then rename) so a reader never sees a partial file; `stale` is never written to the file, and it is the age in seconds of the cached rows (now minus `read_at`), omitted when the list succeeded, so queues prints a STALE line such as `STALE 5m: bead rows as of <read_at> (bd list failed)` only for cached rows. Source: docs/plans/phase-m/requirements.md rules 14, 16 and 22.

### Success Criteria

**Acceptance Criteria:**

- [ ] Run the bd collector with a phase-scoped bd list that succeeds; observe that the phase bead cache file holds exactly `{rows, read_at}` with the listed rows and the read time, that it was written by rename from a temp file, and that the result has no `stale` value.
- [ ] Run the bd collector with a phase-scoped bd list that times out and an existing phase bead cache file; observe that the returned rows equal the cached rows, that `stale` equals now minus the file's `read_at` in seconds, and that the file's bytes are unchanged.
- [ ] Run the bd collector with bd list succeeding and bd ready timing out, then with bd list timing out and bd ready succeeding; observe that the cache file holds no `bd ready` output in either case.
