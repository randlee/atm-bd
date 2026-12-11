# Decision: Dev/fix task.close flow in the atm-bd-lite hook

**Status:** Approved  
**Version:** 0.6.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  
**Decision Date:** 2026-12-02  

---

## ADR-ABD-0003: Dev/fix task.close flow in the atm-bd-lite hook

**Status:** Approved  

### Related Documents

**Requirements:**

- REQ-ABD-0009
- REQ-ABL-0034
- REQ-ABL-0035
- REQ-ABL-0036
- REQ-ABL-0037
- REQ-ABL-0038
- REQ-ABD-0004
- REQ-ABD-0005
- REQ-ABD-0006
- REQ-ABT-0019
- REQ-ABT-0020
- REQ-ABT-0021
- REQ-ABL-0012
- REQ-ABL-0013
- REQ-ABL-0014
- REQ-ABL-0016
- REQ-ABL-0017
- REQ-ABL-0020
- REQ-ABL-0021
- REQ-ABD-0027
- REQ-ABD-0028
- REQ-ABD-0029
- NFR-ABD-0001

**Architecture Decisions:**

- ADR-ABD-0002

### Context

The problem is how the atm-bd-lite task.close hook decides a dev or fix close: which close outcomes it accepts, which it refuses, in what order it checks, and which part a plugin owns.

**Background:**

Forces: atm-bd-lite needs a dev/fix close flow; each profile owns its own task hooks and cron (ADR-ABD-0002). A refusal blocks the agent, so the hook must reject only what the caller can fix, or a close stalls. Evidence must be typed data, never parsed close-reason text (REQ-ABT-0021). Ownership is already checked at task.assign and task.start (REQ-ABL-0014), not at close. Agents ignore warnings and CI (Rand Q18, Q27, Q30), so a change to a pinned hot-path function must be stopped where the agent has to act, at close, yet the hook cap is 2.5 s and most closes touch no hot path. A hook reply can carry a cron.trigger action, so the phase's cron need not wait for its next tick.

**Problem Statement:**

How does the atm-bd-lite task.close hook answer a dev or fix close for every bead status and close outcome?

### Decision

The atm-bd-lite task.close hook dispatches by bead role (REQ-ABD-0009); the dev/fix close handler is the first handler. Each profile owns its own task hooks and cron. The handler follows this flow, copied from Rand's locked design; each edge and decision has one REQ.

```mermaid
flowchart TD
  start(["task.close (dev/fix), atm-bd-lite hook"]) --> request
  request{"stdin deserializes to a typed close request?"}
  bead{"read the bead"}
  route{"this phase's dev/fix bead?"}
  outcome{"task_op.outcome?"}
  claim{"caller still holds the claim (in_progress or hooked, assignee = caller)?"}
  evidence{"report carries one typed fix evidence block (fixed sha or not_reproducible)?"}
  sha{"fixed sha is a commit in the local repository? (git rev-parse --verify --quiet <sha>^{commit})"}
  pins{"hot-path pins in Raptor's local index?"}
  base{"diff base: merge-base of the fixed sha with the profile's base (the bead base field), else with the phase file's integration branch"}
  files{"a changed file (git diff --name-only <base>..<fixed sha>) matches a pinned glob?"}
  touch{"raptor touch check (read-only): touched pins?"}
  label{"each touched pin covered by a hot-path:<NFR-id> bead label?"}
  bench{"close report has one benchmark line per touched NFR? (format only)"}
  verify{"lite verify_dev_evidence passes? (layer block format)"}
  closed{"bead closed?"}
  inbox{"caller's inbox clear?"}
  accept["close + cron.trigger (bead's phase)"]:::ok
  accept-give-back["close + cron.trigger (bead's phase)"]:::ok
  denied-inbox["refused: INBOX_NOT_CLEAR"]:::refused
  not-applicable["not-applicable"]:::na
  refused-claimed["refused: BEAD_STILL_CLAIMED (new ErrorId)"]:::refused
  refused-evidence["refused: FIX_EVIDENCE"]:::refused
  refused-not-closed["refused: BEAD_NOT_CLOSED"]:::refused
  refused-plugin["refused: lite refusal (STACK_NOT_RECORDED)"]:::refused
  refused-read["refused: CACHE_UNAVAILABLE"]:::refused
  refused-git["refused: GIT_UNAVAILABLE (new ErrorId)"]:::refused
  refused-request["refused: REQUEST_INVALID"]:::refused
  refused-hot-path["refused: HOT_PATH_TOUCHED (new ErrorId)"]:::refused
  refused-benchmark["refused: HOT_PATH_BENCHMARK_MISSING (new ErrorId)"]:::refused
  refused-check["refused: HOT_PATH_CHECK_UNAVAILABLE (new ErrorId)"]:::refused
  refused-no-base["refused: PHASE_CONFIG_INVALID (no base)"]:::refused
  request -->|"no"| refused-request
  request -->|"yes"| bead
  bead -->|"not a bead in this repo's DB"| not-applicable
  bead -->|"read fails"| refused-read
  bead -->|"bead"| route
  route -->|"no stage: label, or no phase file for metadata.phase"| not-applicable
  route -->|"stage:qa"| not-applicable
  route -->|"stage:dev or stage:fix"| outcome
  outcome -->|"refused"| claim
  outcome -->|"cancelled"| claim
  outcome -->|"completed"| evidence
  claim -->|"yes"| refused-claimed
  claim -->|"yes, hooked"| refused-claimed
  claim -->|"no"| accept-give-back
  evidence -->|"no block"| refused-evidence
  evidence -->|"block doesn't decode"| refused-evidence
  evidence -->|"not_reproducible (valid; QA bead opens, quality-mgr decides)"| verify
  evidence -->|"fixed sha"| sha
  sha -->|"no"| refused-evidence
  sha -->|"git fails"| refused-git
  sha -->|"yes"| pins
  pins -->|"no raptor or no pins"| verify
  pins -->|"pins"| base
  base -->|"git fails (merge-base)"| refused-git
  base -->|"no base"| refused-no-base
  base -->|"base"| files
  files -->|"git fails (diff)"| refused-git
  files -->|"no"| verify
  files -->|"yes"| touch
  touch -->|"raptor fails or SNAPSHOT_STALE"| refused-check
  touch -->|"none touched"| verify
  touch -->|"touched"| label
  label -->|"no"| refused-hot-path
  label -->|"yes"| bench
  bench -->|"no"| refused-benchmark
  bench -->|"yes"| verify
  verify -->|"refusal"| refused-plugin
  verify -->|"none"| closed
  closed -->|"open"| refused-not-closed
  closed -->|"in_progress"| refused-not-closed
  closed -->|"hooked"| refused-not-closed
  closed -->|"blocked"| refused-not-closed
  closed -->|"deferred"| refused-not-closed
  closed -->|"pinned"| refused-not-closed
  closed -->|"closed"| inbox
  inbox -->|"read fails"| refused-read
  inbox -->|"unread"| denied-inbox
  inbox -->|"pending ack"| denied-inbox
  inbox -->|"clear"| accept
  classDef refused fill:#fde2e1,stroke:#b42318
  classDef ok fill:#dcfae6,stroke:#067647
  classDef na fill:#eaecf0,stroke:#475467
```

Edges are named by their label, prefixed with their decision (for example route "stage:qa"); the edges lite's own close hook implements are stated in REQ-ABL-0034..0038; an edge no lite record names is not implemented by any profile. The sha node is an atm-bd-lite step, run after the evidence decodes and before the plugin's verify_dev_evidence; a not_reproducible close has no sha and skips it. The hot-path step (pins, files, touch, label, bench) is an atm-bd-lite step, run after the fix-sha check and before verify_dev_evidence (REQ-ABD-0027..0029); a not_reproducible close skips the sha check and so skips the hot-path step. Each accept node answers the close, then cron.trigger with delay 0 for the bead's phase (from `phase_bead`, else the request) (REQ-ABL-0036, REQ-ABL-0037). Adapted from an extension profile's dev-fix-close.md (120efc3); differences kept for atm-bd's merged records: the verify node and the plugin refusal name lite's layer block and STACK_NOT_RECORDED (REQ-ABL-0021), and BEAD_STILL_CLAIMED is marked a new ErrorId instead of proposed.

**Key Principles:**

- The atm-bd-lite dev/fix close handler checks that a fixed sha is a commit in the local repository, with `git rev-parse --verify --quiet <sha>^{commit}` (not implemented by any profile; lite checks only that the close sha is 40 lowercase hex characters, REQ-ABL-0035). Its verify_dev_evidence checks only the format of its layer block, not its content (REQ-ABL-0021). Each extension profile owns its own hooks and cron.
- A completed close runs six checks in order (lite runs its stage check and then the closed check, REQ-ABL-0036): evidence decodes as FixEvidence, a fixed sha or not_reproducible (not implemented by any profile), a fixed sha is a commit in the local repository (not implemented by any profile), the hot-path step passes (REQ-ABD-0027..0029), atm-bd-lite verifies it (not implemented by any profile), the bead is closed (REQ-ABL-0036), the inbox is clear (not implemented by any profile); then it is accepted (REQ-ABL-0036).
- The atm-bd-lite hot-path step follows its fix-sha check (approved design, Rand Lee 16:22, 3 Dec 2026). It reads the hot-path pins from Raptor's local index, with no network; no Raptor or no pins passes. It lists `git diff --name-only <base>..<fixed sha>`, where `<base>` is the merge-base of the fixed sha with the base the profile supplies (the bead's `base` field), or, when the profile supplies none, with the phase's integration branch from the phase file (arch-ai, 16:45, 17:05 and 17:25 on 3 Dec 2026); with neither, the close is refused with PHASE_CONFIG_INVALID (arch-ai 17:25); no changed file matching a pinned glob passes, and a git failure of that diff is refused with GIT_UNAVAILABLE, as in the fix-sha check (REQ-ABD-0027; approved by arch-ai, 16:45 on 3 Dec 2026). A `git merge-base` failure, whether exit 1 (no common ancestor) or 128 (ref missing), is refused with GIT_UNAVAILABLE in the same way (ab-lead decision). Otherwise it calls Raptor's read-only touch check, which returns the touched pins as data. A touched pin not covered by a `hot-path:<NFR-id>` bead label is refused with HOT_PATH_TOUCHED, whose cause lists each touched pin that no label covers, and whose remedy is to revert the hot-path change or ask the architect to plan it as a performance bead (REQ-ABD-0028). A labelled close without one benchmark line `benchmark: <NFR-id> <metric>=<value> baseline=<value>` per touched NFR, checked for format only, is refused with HOT_PATH_BENCHMARK_MISSING (REQ-ABD-0029); otherwise the step passes. The touch-check contract is owned by jj-lead (raptor REQ-RAP-0019, raptor #110/#111). A touch check that fails or reports SNAPSHOT_STALE is refused with HOT_PATH_CHECK_UNAVAILABLE; the remedy is to rebuild the Raptor index (Rand Lee, 17:50). The whole dev/fix close hook, including the hot-path step, stays within the 2.5 s hook cap (NFR-ABD-0001).
- Evidence is a git sha or not_reproducible (REQ-ABT-0021). NotReproducible is accepted completion evidence in the dev/fix close flow: it closes the bead, the QA bead opens, and quality-mgr decides (not implemented by any profile; Rand's correction of 2 Dec 15:01).
- A refused or cancelled close is refused only while the caller still holds the claim (REQ-ABL-0037); every other state is accepted with the assignee kept (REQ-ABL-0037, REQ-ABL-0038).
- The hook does not assign the next bead; each accept path triggers the phase's cron instead (REQ-ABL-0038).
- Cited, not restated: applicability (REQ-ABL-0020), bd read failures (REQ-ABD-0005), no network calls (REQ-ABD-0006), refusal on any exception and on a request that does not parse (REQ-ABL-0034), the BEAD_NOT_CLOSED and INBOX_NOT_CLEAR fixes (REQ-ABT-0019, REQ-ABT-0020).
- QA close is a separate, later design; this record does not cover it.

### Rationale

Rejecting only what the caller can fix keeps closes from stalling while still forcing the evidence, the bead state and the inbox on the happy path. A role switch in the lite hook lets the QA handler be added later without touching the dev/fix handler. Each profile controls its own hook and cron behavior. The hot-path step refuses at close because a refusal is the one signal an agent cannot ignore; it runs the touch check only when a changed file matches a pinned glob, so the normal close costs tens of milliseconds within the 2.5 s cap.

### Consequences

**Positive:**

- The dev/fix close flow is specified for atm-bd-lite.
- Every edge of the diagram maps to one REQ, so judge-jev and tests can check the code's match arms against it.
- A refused or cancelled close never stalls on a state outside the caller's control.
- A change to a pinned hot-path function cannot close unless the architect planned it as a performance bead and the close reports its benchmark.

**Negative:**

- A completed close with not_reproducible evidence carries no commit to verify; the QA bead and quality-mgr must decide what follows.
- BEAD_STILL_CLAIMED is a new ErrorId, so atm-bd-types needs a release before the handler can ship.
- Every accepted close also runs the phase's cron at once, so cron work grows with the close rate.
- The lite handler must implement its evidence verification.
- The lite flow runs git in the local repository on every fixed-sha close, so a git failure there refuses the close with GIT_UNAVAILABLE; GIT_UNAVAILABLE is a new ErrorId (approved by ab-lead), so atm-bd-types needs a release before the code follows (bead abd-16d).
- The hot-path step adds three new ErrorIds, HOT_PATH_TOUCHED, HOT_PATH_BENCHMARK_MISSING and HOT_PATH_CHECK_UNAVAILABLE (approved by ab-lead), so atm-bd-types needs a release before the step ships.
- The step depends on Raptor's touch-check contract, owned by jj-lead; until that contract is amended and shipped, the step cannot run.
- A stale Raptor index or a failing touch check refuses the close with HOT_PATH_CHECK_UNAVAILABLE until the index is rebuilt.
- A phase whose profile supplies no base and whose phase file lacks `integration_branch` refuses every hot-path close with PHASE_CONFIG_INVALID; a lite phase without a bead base must set this optional shared field (REQ-ABT-0023).
- The benchmark line is checked for format only, so a close may report a worse result and still pass; review must read it.

### Alternatives Considered

#### Alternative 1: One shared close flow for every profile

**Description:**

Each profile uses the same task.close flow and supplies only evidence verification.

**Pros:**

- A common close flow has one implementation.

**Cons:**

- Profiles cannot own their task.close behavior independently.

**Why Rejected:**

Each profile owns its own task hooks and cron (ADR-ABD-0002).

#### Alternative 2: Refuse not_reproducible as completion evidence

**Description:**

Refuse a completed close whose evidence is FixEvidence::NotReproducible, so a bug that will not reproduce closes as refused.

**Pros:**

- Every completed close carries a commit to verify.

**Cons:**

- A dev who cannot reproduce a bug cannot complete the task, and the decision moves from quality-mgr to the lead.

**Why Rejected:**

Rand's correction of 2 Dec 15:01: "not_reproducible IS valid dev/fix evidence. It closes the bead, the QA bead opens, and quality-mgr decides."

#### Alternative 3: Refuse every unexpected state on a refused or cancelled close

**Description:**

Reject a refused or cancelled close unless the bead is open and assigned to the caller.

**Pros:**

- Stricter bead hygiene.

**Cons:**

- A race, a blocked bead or another agent's close would stall the caller.

**Why Rejected:**

The rule is to reject only what the caller can fix; the lead handles the rest.

#### Alternative 4: The hook assigns the next bead

**Description:**

On accept, the hook picks and assigns the next ready bead.

**Pros:**

- Work flows without waiting for cron.

**Cons:**

- Puts assignment inside a 2.5 s hook and duplicates the cron's work.

**Why Rejected:**

Assignment belongs to the phase's cron, triggered by cron.trigger after atm-core 1.6.7+.

#### Alternative 5: Warn on a hot-path touch instead of refusing

**Description:**

The close passes and the hook adds a warning naming the touched pins, as Raptor's touch check reports them.

**Pros:**

- No close is blocked by a hot-path touch.

**Cons:**

- Agents ignore warnings and CI, so hot paths regress unnoticed.

**Why Rejected:**

Rand Q18, Q27 and Q30: enforcement lives where agents must act, the task.close refusal.

#### Alternative 6: Run the touch check on every close

**Description:**

Call Raptor's touch check on every fixed-sha close, without first matching changed files against the pinned globs.

**Pros:**

- One code path.

**Cons:**

- Every close pays for a tree-sitter parse inside the 2.5 s hook cap.

**Why Rejected:**

The approved design filters by pinned glob first so the normal close stays at tens of milliseconds.

### Implementation

Source: Rand Lee locked the dev/fix task.close design at 14:52 PT on 2 Dec 2026 (share/atm-bd/task-close-hook-dev.html, flow diagram in ADR-ABD-0003). The current decision scopes that dev/fix flow to atm-bd-lite; each profile owns its own task hooks and cron. Correction (Rand Lee, 2 Dec 2026 15:01 PT, relayed by arch-ai): "not_reproducible IS valid dev/fix evidence. It closes the bead, the QA bead opens, and quality-mgr decides." Contradictions with atm-bd-lite records are listed in the PR, not edited here. Ruling (Rand Lee, 3 Dec 2026 15:42, Q29): "the fix-sha git check moves into the shared close flow". Rand's MVP directive of 4 Dec, relayed by arch-ab 21:46 (item 6), scopes this flow to atm-bd-lite. In that flow the check runs as its own step after the evidence decodes and before verify_dev_evidence.

Hot-path step: design approved by Rand Lee at 16:22 on 3 Dec 2026 (share/sc-ai/hot-path-close-hook-design.md). The label `hot-path:<NFR-id>` and the benchmark line format `benchmark: <NFR-id> <metric>=<value> baseline=<value>` come from that design; HOT_PATH_TOUCHED and HOT_PATH_BENCHMARK_MISSING are approved by ab-lead. The step depends on Raptor's touch-check contract, owned by jj-lead (raptor REQ-RAP-0019, amended under raptor #110/#111): read-only, returns the touched pins as data, never exits non-zero for a touch, and refuses a stale index with SNAPSHOT_STALE. The diff base and its refusals are stated in Key Principles (arch-ai, 16:45, 17:05 and 17:25 on 3 Dec 2026; ab-lead for a `git merge-base` failure). Rand Lee approved these records at 17:50; ab-lead approved HOT_PATH_CHECK_UNAVAILABLE. Dependency: the fallback reads the phase's integration branch from the phase file. `integration_branch` is an optional shared PhaseConfig field (Rand Lee, 17:50 on 3 Dec 2026; REQ-ABT-0023), with the same name and meaning as the key atm-bd-lite already documents (plugins/atm-bd-lite/SKILL.md). A not_reproducible close has no fixed sha, so it skips the fix-sha check and with it the hot-path step.

Version 0.6.0 (Rand Lee's ruling of 10 Dec 2026, relayed by arch-ai: records describe the one implementation that compiles): the shared close-hook records REQ-ABD-0007 and REQ-ABD-0010..0017 are deprecated; the rules lite's own task.close hook implements are REQ-ABL-0034..0038, and the citations above name those records or say that no profile implements a step.
