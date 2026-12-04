# Requirement: Hot-path step refuses a labelled close without a benchmark line

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-03  
**Last Updated:** 2026-12-03  
**Owner:** Rand Lee  

---

## REQ-ABD-0029: Hot-path step refuses a labelled close without a benchmark line

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- When every touched pin has a covering hot-path label and the close report lacks a benchmark line for the NFR of a touched pin, the hot-path step MUST refuse the close with HOT_PATH_BENCHMARK_MISSING.
- The hot-path step MUST check only the format of a benchmark line.

### Rationale

A labelled change is allowed because it aims to improve the hot path's benchmark, so its close must carry the benchmark result, one line per touched NFR. The hook does not run or judge the benchmark: it checks the line's format only, which keeps it inside the 2.5 s hook cap and leaves the result to review.

### Success Criteria

**Acceptance Criteria:**

- [ ] On a bead labelled `hot-path:NFR-FIX-0001`, send a completed close whose touch check returns the NFR-FIX-0001 pin and whose close report has no benchmark line, and verify the reply is refused with HOT_PATH_BENCHMARK_MISSING and verify_dev_evidence is not called.
- [ ] Repeat with the close report line `benchmark: NFR-FIX-0001 p99_ms=4.1 baseline=5.0` and verify the hot-path step passes.
- [ ] Repeat with `benchmark: NFR-FIX-0001 p99_ms=9.0 baseline=5.0`, a worse value, and verify the hot-path step passes.
- [ ] Repeat with `benchmark: NFR-FIX-0001 p99_ms=4.1`, which lacks the baseline, and verify the reply is refused with HOT_PATH_BENCHMARK_MISSING.
- [ ] On a bead labelled for NFR-FIX-0001 and NFR-FIX-0002 with both pins touched, send a close report with a benchmark line for NFR-FIX-0001 only and verify the reply is refused with HOT_PATH_BENCHMARK_MISSING.

### Dependencies

**Related:**

- REQ-ABD-0027
- REQ-ABD-0028

### Implementation Notes

Source: hot-path enforcement design approved by Rand Lee at 16:22 on 3 Dec 2026 (share/sc-ai/hot-path-close-hook-design.md), from Rand Q18, Q27 and Q30: agents ignore warnings and CI, so enforcement lives in the task.close refusal. The label `hot-path:<NFR-id>` and the benchmark line format `benchmark: <NFR-id> <metric>=<value> baseline=<value>` come from that design. HOT_PATH_TOUCHED and HOT_PATH_BENCHMARK_MISSING are new ErrorIds approved by ab-lead. Dependency: the touch check is Raptor's read-only hot-path touch check (raptor REQ-RAP-0019 as amended under raptor #110/#111); jj-lead owns that contract, which returns the touched pins as data, never exits non-zero for a touch, and refuses a stale index with SNAPSHOT_STALE. When the touch check fails or reports SNAPSHOT_STALE, the close is refused with HOT_PATH_CHECK_UNAVAILABLE (Rand Lee, 17:50 on 3 Dec 2026; REQ-ABD-0028). Diagram edges covered (ADR-ABD-0003): label "yes"; bench "no"; bench "yes".

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0003