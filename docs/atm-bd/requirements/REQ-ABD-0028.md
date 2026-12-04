# Requirement: Hot-path step refuses a touched pin without a hot-path label

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-03  
**Last Updated:** 2026-12-03  
**Owner:** Rand Lee  

---

## REQ-ABD-0028: Hot-path step refuses a touched pin without a hot-path label

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- When a touched pin has no covering hot-path label on the bead, the hot-path step MUST refuse the close with HOT_PATH_TOUCHED.
- The cause of a HOT_PATH_TOUCHED refusal MUST list each touched pin that no hot-path label covers.

### Rationale

Only a change planned to improve a hot path's benchmark may touch it; the architect marks such a bead with a hot-path label at planning. Any other touch is refused at close, where the agent must act, because agents ignore warnings and CI. Listing the pins tells the agent exactly what to revert. The remedy of the refusal is to revert the hot-path change, or to ask the architect to plan it as a performance bead.

### Success Criteria

**Acceptance Criteria:**

- [ ] Send a completed close whose touch check returns the pin of NFR-FIX-0001 on a bead with no hot-path label and verify the reply is refused with HOT_PATH_TOUCHED, its cause names that pin, and verify_dev_evidence is not called.
- [ ] Send a completed close whose touch check returns pins of NFR-FIX-0001 and NFR-FIX-0002 on a bead labelled `hot-path:NFR-FIX-0001` only and verify the reply is refused with HOT_PATH_TOUCHED and its cause lists the NFR-FIX-0002 pin and not the NFR-FIX-0001 pin.
- [ ] Verify the fix of a HOT_PATH_TOUCHED refusal says to revert the hot-path change or ask the architect to plan it as a performance bead.
- [ ] Send a completed close whose touch check returns no pin and verify the hot-path step passes.
- [ ] Send a completed close whose touch check exits with an error, and again one whose touch check reports SNAPSHOT_STALE, and verify each reply is refused with HOT_PATH_CHECK_UNAVAILABLE, its fix says to rebuild the Raptor index, and verify_dev_evidence is not called.

### Dependencies

**Related:**

- REQ-ABD-0027
- REQ-ABD-0029

### Implementation Notes

Source: hot-path enforcement design approved by Rand Lee at 16:22 on 3 Dec 2026 (share/sc-ai/hot-path-close-hook-design.md), from Rand Q18, Q27 and Q30: agents ignore warnings and CI, so enforcement lives in the task.close refusal. The label `hot-path:<NFR-id>` and the benchmark line format `benchmark: <NFR-id> <metric>=<value> baseline=<value>` come from that design. HOT_PATH_TOUCHED and HOT_PATH_BENCHMARK_MISSING are new ErrorIds approved by ab-lead. Dependency: the touch check is Raptor's read-only hot-path touch check (raptor REQ-RAP-0019 as amended under raptor #110/#111); jj-lead owns that contract, which returns the touched pins as data, never exits non-zero for a touch, and refuses a stale index with SNAPSHOT_STALE. When the touch check fails or reports SNAPSHOT_STALE, the close is refused with HOT_PATH_CHECK_UNAVAILABLE, whose remedy is to rebuild the Raptor index (Rand Lee, 17:50 on 3 Dec 2026; id approved by ab-lead); it is a new ErrorId, so atm-bd-types needs a release before the step ships. Diagram edges covered (ADR-ABD-0003): touch "none touched"; touch "touched"; touch "raptor fails or SNAPSHOT_STALE"; label "no".

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0003