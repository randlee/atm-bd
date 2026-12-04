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
- [ ] In a lite phase, on a bead whose `base` field is `develop`, advance `develop` with a commit that changes `src/hot/b.rs` after the bead branched, then send a completed close whose fixed sha changes only `README.md`, and verify the diff base is `git merge-base develop <fixed sha>` and the hot-path step passes without calling the touch check.
- [ ] In a hexide phase, send a completed close for a bead whose wave bead records base commit `<c>`, and verify the diff base is `git merge-base <c> <fixed sha>`.
- [ ] In a phase whose profile supplies no base and whose phase file sets `integration_branch = "develop"` (today only lite sets it, pending Rand Lee's approval of a shared key), send a completed close and verify the diff base is `git merge-base develop <fixed sha>`.
- [ ] With one hot-path pin, in a phase whose profile supplies no base and whose phase file has no `integration_branch`, send a completed close and verify the reply is refused with PHASE_CONFIG_INVALID, no git diff runs and the touch check is not called.
- [ ] With one hot-path pin, send a completed close while `git merge-base` exits 1 (no common ancestor), and again while it exits 128 (ref missing), for both the profile base and the integration-branch fallback, and verify each reply is refused with GIT_UNAVAILABLE and the touch check is not called.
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

Source: hot-path enforcement design approved by Rand Lee at 16:22 on 3 Dec 2026 (share/sc-ai/hot-path-close-hook-design.md), from Rand Q18, Q27 and Q30: agents ignore warnings and CI, so enforcement lives in the task.close refusal. The label `hot-path:<NFR-id>` and the benchmark line format `benchmark: <NFR-id> <metric>=<value> baseline=<value>` come from that design. HOT_PATH_TOUCHED and HOT_PATH_BENCHMARK_MISSING are new ErrorIds approved by ab-lead. Dependency: the touch check is Raptor's read-only hot-path touch check (raptor REQ-RAP-0019 as amended under raptor #110/#111); jj-lead owns that contract, which returns the touched pins as data, never exits non-zero for a touch, and refuses a stale index with SNAPSHOT_STALE. The diff base `<base>` is the merge-base of the fixed sha with the base the profile supplies (lite: the bead's `base` field; hexide: the wave bead's recorded base commit), or, when the profile supplies none, with the phase's integration branch from the phase file (arch-ai, 16:45 and 17:05; the merge-base for the profile base confirmed 17:25, 3 Dec 2026). With no profile base and no `integration_branch`, the close is refused with PHASE_CONFIG_INVALID, an existing ErrorId; GIT_UNAVAILABLE does not fit because no git command fails (arch-ai 17:25). A `git merge-base` failure, exit 1 or 128, is refused with GIT_UNAVAILABLE (ab-lead decision; arch-ai 17:05). Dependency: the fallback reads the phase's integration branch from the phase file. `integration_branch` exists today only as a top-level phase-file key that atm-bd-lite documents (plugins/atm-bd-lite/SKILL.md; atm-bd-types PhaseFile keys); it is not a PhaseConfig shared field (REQ-ABT-0023), Making it a shared key for every profile is a new public key and needs Rand Lee's approval (arch-ai recommends it). See ADR-ABD-0003. When the touch check fails or reports SNAPSHOT_STALE, the close is refused with HOT_PATH_CHECK_UNAVAILABLE (Rand Lee, 17:50 on 3 Dec 2026; REQ-ABD-0028). A not_reproducible close has no fixed sha, so it skips the fix-sha check and with it the hot-path step (ADR-ABD-0003 flow). Diagram edges covered (ADR-ABD-0003): sha "yes"; pins "no raptor or no pins"; pins "pins"; files "no"; files "yes"; base "git fails (merge-base)"; base "no base"; base "base"; files "git fails (diff)".

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0003