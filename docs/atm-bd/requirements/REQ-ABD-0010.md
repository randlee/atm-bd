# Requirement: Dev/fix completed-close checks run in order

**Status:** Deprecated  
**Version:** 0.4.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABD-0010: Dev/fix completed-close checks run in order

**Status:** Deprecated  

### Requirement Statement

Deprecated 2026-12-10 by Rand Lee's ruling (relayed by arch-ai): records describe the one implementation that compiles; each profile owns its close hook. Lite's own close hook implements the check order as REQ-ABL-0036 and a format-only sha check as REQ-ABL-0035; the local-commit check and GIT_UNAVAILABLE are not implemented by any profile. The statements below are kept for history.

**MUST statements:**

- For a completed close, the dev/fix close handler MUST answer with the refusal of the first completed-close check, in order, that refuses.
- When the fixed sha of a completed close is not a commit in the local repository, the dev/fix close handler MUST answer refused with FIX_EVIDENCE.
- When a git failure ends the fix-sha check of a completed close, the dev/fix close handler MUST answer refused with GIT_UNAVAILABLE.

### Rationale

The diagram runs evidence, the fix-sha check, the hot-path step (REQ-ABD-0027..0029), plugin verification, bead state and inbox in that order; a fixed order gives one answer when more than one check fails, and the cheapest remedy the caller can act on comes first. The atm-bd-lite flow runs the fix-sha check with `git rev-parse --verify --quiet <sha>^{commit}` in the local repository before its evidence verification. Each profile owns its own task hooks and cron. Exit 1 means the commit is absent, which the caller can fix, so it stays FIX_EVIDENCE; a git failure (git cannot start, exits with another error, or times out) is not the caller's evidence, so it is refused with GIT_UNAVAILABLE, a new ErrorId approved by ab-lead, and no plugin call is made.

### Success Criteria

**Acceptance Criteria:**

- [ ] Send a completed close that fails every completed-close check and verify the reply is the FIX_EVIDENCE refusal.
- [ ] Repeat with each earlier check made to pass in turn and verify the reply is the refusal of the next failing check: FIX_EVIDENCE for a fixed sha that is not a commit, then the hot-path step's refusals, HOT_PATH_TOUCHED and then HOT_PATH_BENCHMARK_MISSING, then the plugin's refusal, then BEAD_NOT_CLOSED, then INBOX_NOT_CLEAR.
- [ ] Send a completed close whose fixed sha is 40 hex characters that name no commit in the local repository and verify the reply is refused with FIX_EVIDENCE and verify_dev_evidence is not called.
- [ ] Send a completed close whose fixed sha names a commit in the local repository and verify the fix-sha check runs `git rev-parse --verify --quiet <sha>^{commit}` and does not refuse.
- [ ] Send a completed close with not_reproducible evidence and verify no git command runs.
- [ ] Send a completed close with a fixed sha while the fix-sha check's git exits 128, and again while it times out, and verify each reply is refused with GIT_UNAVAILABLE and verify_dev_evidence is not called. This pins the target behaviour: the code merged in #52 maps a git failure to CACHE_UNAVAILABLE, and bead abd-16d changes it.

### Dependencies

**Related:**

- REQ-ABD-0011
- REQ-ABD-0012
- REQ-ABD-0013
- REQ-ABD-0014
- REQ-ABD-0015
- REQ-ABD-0027

### Implementation Notes

Source: Rand Lee locked the dev/fix task.close design at 14:52 PT on 2 Dec 2026 (share/atm-bd/task-close-hook-dev.html, flow diagram in ADR-ABD-0003). arch-ai relayed: "evidence = git sha for now; ONE shared hook in atm_bd; the plugin supplies only evidence verification; task.close dispatches by role through an outer switch in atm_bd.hook.run, dev/fix handler first." Ruling (Rand Lee, 3 Dec 2026 15:42, Q29): the fix-sha git check moves into the shared close flow, as its own step after the evidence decodes and before the plugin's verify_dev_evidence. Hot-path step (design approved by Rand Lee, 16:22 on 3 Dec 2026): it is a completed-close check run after the fix-sha check and before verify_dev_evidence.

Diagram edges covered (ADR-ABD-0003, by decision and label): outcome "completed"; evidence "fixed sha"; sha "no"; sha "git fails"; sha "yes"; evidence "not_reproducible (valid; QA bead opens, quality-mgr decides)"; verify "none"; closed "closed".

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0003
