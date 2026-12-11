# Requirement: The lite cron closes a finished parent after a fresh read

**Status:** Deprecated  
**Version:** 0.2.0  
**Created:** 2026-12-10  
**Last Updated:** 2026-12-11  
**Owner:** Rand Lee  

---

## REQ-ABL-0041: The lite cron closes a finished parent after a fresh read

**Status:** Deprecated  

### Requirement Statement

Deprecated 2026-12-11 by Rand Lee's ruling of 11 Dec 2026 (09:31 PT): "This should be a single function in atm-bd, not everyone copy redundant code." The lite cron has no close code of its own; it calls atm_bd.close_parents: REQ-ABD-0060. The statements below are kept for history.

**MUST statements:**

- For each lite finished parent, the lite cron MUST read its children with `bd list -l phase-<phase> --exclude-label anchor --parent <id> --all -n 0 --json` before it closes it.
- When that read returns at least one child and every child it returns is closed, the lite cron MUST close the lite finished parent with `bd close`.

### Rationale

The tick's bd list read can be out of date when a parent is handled, so the cron re-checks the parent's children with bd before it closes it, and a parent whose child reopened is left alone. After each close the cron reads bd ready again, so a parent of the closed parent can close, and the beads the closed parent blocked can be assigned, in the same tick.

### Success Criteria

**Acceptance Criteria:**

- [ ] For a ready parent with one closed child, a tick runs `bd list -l phase-p1 --exclude-label anchor --parent <parent> --all -n 0 --json`, then `bd close <parent> --reason "children closed" --json`, then `bd ready -l phase-p1 --exclude-label anchor -n 0 --json` again.
- [ ] For a ready root whose only child is a ready group whose only child is closed, a tick closes the group and then the root.
- [ ] For a parent whose children in the tick's bd list read are closed but whose `bd list --parent` read shows an open child, a tick runs no `bd close` for it.
- [ ] For a parent with all children closed that bd ready does not report, a tick runs no `bd close` for it.
- [ ] When `bd close` of one parent fails, the tick still assigns dispatchable beads and reports the skipped parent in cron-output.

### Dependencies

**Related:**

- REQ-ABL-0027
- REQ-ABL-0039
- REQ-ABL-0044
- REQ-ABD-0030
- REQ-ABD-0031

### Implementation Notes

Source: Rand Lee's ruling of 10 Dec 2026 (10:57), relayed by arch-ai: the lite dispatcher assigns each ready bead to its named assignee with the bead's template and metadata as vars, caps by roster max_tasks (missing or malformed is 1, cap 2 x max_tasks), and closes parents whose children are all closed after a re-read; it takes no base_commit from a stack and reads no stack. Rehomed from REQ-ABD-0030. Rand Lee's ruling of 10 Dec 2026 (18:44), relayed by arch-ai: bd_cache_rs is not usable; the close pass uses bd list with the same scope as `bd ready -l phase-<phase> --exclude-label anchor -n 0 --json` plus bd close. Implemented in PR #206 at plugins/atm-bd-lite/scripts/atm-bd-cron-impl.py:37-116: phase bd list read 37-48, lite finished parent test 54-69 (close_types read 30-31, type test 62), children re-read 75-88, re-check 89-91, close 92-101, per-bead skip 102-103, bd ready re-read after a close 104-116. Tested by plugins/atm-bd-lite/tests/test_cron.py test_parent_recheck_and_nested_close, test_parent_not_reported_ready_is_not_closed, test_reopened_child_prevents_parent_close and test_parent_bd_failure_is_reported_and_other_work_continues.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0004