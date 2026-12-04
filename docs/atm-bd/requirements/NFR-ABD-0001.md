# Requirement: Dev/fix close hook finishes within the 2.5 s hook cap

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-03  
**Last Updated:** 2026-12-03  
**Owner:** Rand Lee  

---

## NFR-ABD-0001: Dev/fix close hook finishes within the 2.5 s hook cap

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- The dev/fix close hook MUST finish a task close within 2.5 s, from process launch to exit, on rand-m5 and rand-m4.
- For one task close, the hot-path step MUST call the touch check at most once.

### Rationale

The hook cap is 2.5 s, and the close hook owns that budget, so the bound moves here from raptor's REQ-RAP-0019 (arch-ai, 16:45 on 3 Dec 2026). The hot-path step's pin lookup and diff are fast; only the touch check parses code, so the step calls it at most once, and only when a changed file matches a pinned glob (REQ-ABD-0027). Tests bound the work, not the wall clock, so they stay deterministic; the time bound is checked by a measured benchmark.

### Success Criteria

**Acceptance Criteria:**

- [ ] Before rollout, jj-lead runs the close-hook benchmark on the sc-runtime repository on rand-m5 and on rand-m4: three sequential task closes for each case (no hot-path pin, no changed file matching a pinned glob, changed files matching pinned globs), and verifies the largest elapsed time from hook process launch to exit is at most 2.5 s. The record of the run names the machine, the sc-runtime and Raptor index revisions, the command, the changed-file and pin counts and each elapsed time.
- [ ] In a test with a stubbed touch check, send a completed close whose fixed sha changes three files matching the globs of two hot-path pins and verify the touch check is called exactly once.
- [ ] In the same test, send a completed close whose changed files match no pinned glob and verify the touch check is not called.
- [ ] Verify no test of the dev/fix close hook asserts on elapsed wall-clock time.

### Dependencies

**Related:**

- REQ-ABD-0027
- REQ-ABD-0028
- REQ-ABD-0029

### Implementation Notes

Source: the hot-path design approved by Rand Lee at 16:22 on 3 Dec 2026 (share/sc-ai/hot-path-close-hook-design.md): "Budget: the hook cap is 2.5 s; steps 1-2 dominate and are fast. jj-lead measures the step on sc-runtime before rollout." Moved from raptor REQ-RAP-0019 (raptor branch records/hot-path-close-hook, statement "A hot-path touch check on the sc-runtime repository MUST finish within 2.5 s from process launch to exit" and its benchmark criterion) into atm-bd's close-hook records, because the hook owns the budget (arch-ai, 16:45 on 3 Dec 2026). The touch-check contract stays with jj-lead (raptor #110/#111).

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0003