# Requirement: Hot-path step passes when no hot-path pin applies

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-03  
**Last Updated:** 2026-12-03  
**Owner:** Rand Lee  

---

## REQ-ABD-0027: Hot-path step passes when no hot-path pin applies

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- When the local repository has no hot-path pin, the hot-path step MUST pass.
- When no changed file matches a pinned glob, the hot-path step MUST pass without running the touch check.

### Rationale

A git failure of the diff is refused with GIT_UNAVAILABLE, as in the fix-sha check (approved by arch-ai, 16:45 on 3 Dec 2026, matching ADR-ABD-0003's git edge). Most closes touch no hot path, so the step must stay cheap: reading the pins and listing the changed files take tens of milliseconds, well inside the 2.5 s hook cap, and only a matching file pays for the touch check's parse. A repository without Raptor, or without pins, has nothing to enforce. jj-lead measures the step on sc-runtime before rollout.

### Success Criteria

**Acceptance Criteria:**

- [ ] In a repository without Raptor, send a completed close with a fixed sha and verify the hot-path step passes and no Raptor command runs.
- [ ] In a repository whose Raptor index has no hot_path = true pointer, send a completed close with a fixed sha and verify the hot-path step passes.
- [ ] With one hot-path pin whose glob is `src/hot/*.rs`, send a completed close whose diff changes only `README.md` and verify the hot-path step passes and the touch check is not called.
- [ ] With the same pin, send a completed close whose diff changes `src/hot/a.rs` and verify the touch check is called once with the fixed sha.
- [ ] On a stack layer whose base branch is `develop`, advance `develop` with a commit that changes `src/hot/b.rs` after the layer branched, then send a completed close whose fixed sha changes only `README.md`, and verify the diff base is `git merge-base develop <fixed sha>` and the hot-path step passes without calling the touch check.
- [ ] With one hot-path pin, send a completed close while `git merge-base` exits 1 (no common ancestor), and again while it exits 128 (ref missing), and verify each reply is refused with GIT_UNAVAILABLE and the touch check is not called.
- [ ] With one hot-path pin, send a completed close while `git diff --name-only` exits 128, and again while it times out, and verify each reply is refused with GIT_UNAVAILABLE, the touch check is not called and verify_dev_evidence is not called.
- [ ] Send a completed close whose fixed sha fails the fix-sha check and verify the hot-path step does not run.
- [ ] With one hot-path pin, send a completed close with not_reproducible evidence and verify the hot-path step does not run: no git diff and no touch check.

### Dependencies

**Related:**

- REQ-ABD-0010
- REQ-ABD-0028
- REQ-ABD-0029
- NFR-ABD-0001

### Implementation Notes

Source: hot-path enforcement design approved by Rand Lee at 16:22 on 3 Dec 2026 (share/sc-ai/hot-path-close-hook-design.md), from Rand Q18, Q27 and Q30: agents ignore warnings and CI, so enforcement lives in the task.close refusal. The label `hot-path:<NFR-id>` and the benchmark line format `benchmark: <NFR-id> <metric>=<value> baseline=<value>` come from that design. HOT_PATH_TOUCHED and HOT_PATH_BENCHMARK_MISSING are new ErrorIds approved by ab-lead. Dependency: the touch check is Raptor's read-only hot-path touch check (raptor REQ-RAP-0019 as amended under raptor #110/#111); jj-lead owns that contract, which returns the touched pins as data, never exits non-zero for a touch, and refuses a stale index with SNAPSHOT_STALE. The diff base `<base>` is the merge-base of the stack layer's base branch and the fixed sha (arch-ai, 16:45 on 3 Dec 2026). A `git merge-base` failure, exit 1 or 128, is refused with GIT_UNAVAILABLE (ab-lead decision). Not decided here (ADR-ABD-0003 open question 2, for Rand Lee or arch-ai): where the step takes the stack layer's base branch from for each profile, and what it does when the bead names none, as in a profile without a stack layer or a lite bead with no base branch. What the step does when the Raptor call fails or reports SNAPSHOT_STALE is not decided here: ADR-ABD-0003 lists it as an open question for Rand Lee. A not_reproducible close has no fixed sha, so it skips the fix-sha check and with it the hot-path step (ADR-ABD-0003 flow). Diagram edges covered (ADR-ABD-0003): sha "yes"; pins "no raptor or no pins"; pins "pins"; files "no"; files "yes"; files "git fails (merge-base or diff)".

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0003