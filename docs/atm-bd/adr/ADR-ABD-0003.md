# Decision: Dev/fix task.close flow in the shared atm_bd hook

**Status:** Approved  
**Version:** 0.5.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-04  
**Owner:** Rand Lee  
**Decision Date:** 2026-12-02  

---

## ADR-ABD-0003: Dev/fix task.close flow in the shared atm_bd hook

**Status:** Approved  

### Related Documents

**Requirements:**

- REQ-ABD-0009
- REQ-ABD-0010
- REQ-ABD-0011
- REQ-ABD-0012
- REQ-ABD-0013
- REQ-ABD-0014
- REQ-ABD-0015
- REQ-ABD-0016
- REQ-ABD-0017
- REQ-ABD-0004
- REQ-ABD-0005
- REQ-ABD-0006
- REQ-ABD-0007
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

The problem is how the shared task.close hook decides a dev or fix close: which close outcomes it accepts, which it refuses, in what order it checks, and which part a plugin owns.

**Background:**

Forces: atm-bd-lite and every extension profile need the same close flow and differ only in the evidence they verify (ADR-ABD-0002 puts the shared plumbing in atm_bd). A refusal blocks the agent, so the hook must reject only what the caller can fix, or a close stalls. Evidence must be typed data, never parsed close-reason text (REQ-ABT-0021). Ownership is already checked at task.assign and task.start (REQ-ABL-0014), not at close. Agents ignore warnings and CI (Rand Q18, Q27, Q30), so a change to a pinned hot-path function must be stopped where the agent has to act, at close, yet the hook cap is 2.5 s and most closes touch no hot path. atm-core cannot yet trigger the phase's cron from a hook reply; that arrives with atm-core 1.6.7+.

**Problem Statement:**

How does the one shared task.close hook answer a dev or fix close for every bead status and close outcome, and what does each plugin supply?

### Decision

task.close dispatches by bead role through an outer switch in atm_bd.hook.run (REQ-ABD-0009); the dev/fix close handler is the first handler. The handler follows this flow, copied from Rand's locked design; each edge and decision has one REQ.

```mermaid
flowchart TD
  start(["task.close (dev/fix), shared atm_bd hook"]) --> request
  request{"stdin deserializes to a typed close request?"}
  bead{"read the bead"}
  route{"this phase's dev/fix bead?"}
  outcome{"task_op.outcome?"}
  claim{"caller still holds the claim (in_progress or hooked, assignee = caller)?"}
  evidence{"report carries one typed fix evidence block (fixed sha or not_reproducible)?"}
  sha{"fixed sha is a commit in the local repository? (git rev-parse --verify --quiet <sha>^{commit})"}
  pins{"hot-path pins in Raptor's local index?"}
  base{"diff base: merge-base of the fixed sha with the profile's base (lite: bead base field; an extension profile: the base it records), else with the phase file's integration branch"}
  files{"a changed file (git diff --name-only <base>..<fixed sha>) matches a pinned glob?"}
  touch{"raptor touch check (read-only): touched pins?"}
  label{"each touched pin covered by a hot-path:<NFR-id> bead label?"}
  bench{"close report has one benchmark line per touched NFR? (format only)"}
  verify{"plugin verify_dev_evidence passes? (lite: layer block format)"}
  closed{"bead closed?"}
  inbox{"caller's inbox clear?"}
  accept["close + cron.trigger (bead's phase)"]:::ok
  accept-give-back["close + cron.trigger (bead's phase)"]:::ok
  denied-inbox["refused: INBOX_NOT_CLEAR"]:::refused
  not-applicable["not-applicable"]:::na
  refused-claimed["refused: BEAD_STILL_CLAIMED (new ErrorId)"]:::refused
  refused-evidence["refused: FIX_EVIDENCE"]:::refused
  refused-not-closed["refused: BEAD_NOT_CLOSED"]:::refused
  refused-plugin["refused: plugin refusal (lite: STACK_NOT_RECORDED)"]:::refused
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

Edges are named by their label, prefixed with their decision (for example route "stage:qa"); each REQ-ABD-0009..0017 names the edges it covers. The sha node is a shared step in atm_bd, run after the evidence decodes and before the plugin's verify_dev_evidence; a not_reproducible close has no sha and skips it. The hot-path step (pins, files, touch, label, bench) is a shared step in atm_bd, run after the fix-sha check and before verify_dev_evidence (REQ-ABD-0027..0029); a not_reproducible close skips the sha check and so skips the hot-path step. Each accept node answers the close, then cron.trigger with delay 0 for the bead's phase (from `phase_bead`, not the request) (REQ-ABD-0015, REQ-ABD-0017). Adapted from an extension profile's dev-fix-close.md (120efc3); differences kept for atm-bd's merged records: the verify node and the plugin refusal name lite's layer block and STACK_NOT_RECORDED (REQ-ABL-0021), and BEAD_STILL_CLAIMED is marked a new ErrorId instead of proposed.

**Key Principles:**

- One shared handler, task_close(req, bead, profile, inbox), lives in atm_bd; the plugin supplies only verify_dev_evidence(req, bead) (REQ-ABD-0012). The shared handler, not the plugin, checks that a fixed sha is a commit in the local repository, with `git rev-parse --verify --quiet <sha>^{commit}` (REQ-ABD-0010). atm-bd-lite checks only the format of its layer block, not its content (REQ-ABL-0021); an extension profile adds any further checks it needs.
- A completed close runs six checks in order (REQ-ABD-0010): evidence decodes as FixEvidence, a fixed sha or not_reproducible (REQ-ABD-0011), a fixed sha is a commit in the local repository (REQ-ABD-0010), the hot-path step passes (REQ-ABD-0027..0029), the plugin verifies it (REQ-ABD-0012), the bead is closed (REQ-ABD-0013), the inbox is clear (REQ-ABD-0014); then it is accepted (REQ-ABD-0015).
- The hot-path step follows the fix-sha check for every profile (approved design, Rand Lee 16:22, 3 Dec 2026). It reads the hot-path pins from Raptor's local index, with no network; no Raptor or no pins passes. It lists `git diff --name-only <base>..<fixed sha>`, where `<base>` is the merge-base of the fixed sha with the base the profile supplies (lite: the bead's `base` field; an extension profile: the base commit it records), or, when the profile supplies none, with the phase's integration branch from the phase file (arch-ai, 16:45, 17:05 and 17:25 on 3 Dec 2026); with neither, the close is refused with PHASE_CONFIG_INVALID (arch-ai 17:25); no changed file matching a pinned glob passes, and a git failure of that diff is refused with GIT_UNAVAILABLE, as in the fix-sha check (REQ-ABD-0027; approved by arch-ai, 16:45 on 3 Dec 2026). A `git merge-base` failure, whether exit 1 (no common ancestor) or 128 (ref missing), is refused with GIT_UNAVAILABLE in the same way (ab-lead decision). The phase file's integration branch is a dependency for profiles other than lite (Implementation). Otherwise it calls Raptor's read-only touch check, which returns the touched pins as data. A touched pin not covered by a `hot-path:<NFR-id>` bead label is refused with HOT_PATH_TOUCHED, whose cause lists each touched pin that no label covers, and whose remedy is to revert the hot-path change or ask the architect to plan it as a performance bead (REQ-ABD-0028). A labelled close without one benchmark line `benchmark: <NFR-id> <metric>=<value> baseline=<value>` per touched NFR, checked for format only, is refused with HOT_PATH_BENCHMARK_MISSING (REQ-ABD-0029); otherwise the step passes. The touch-check contract is owned by jj-lead (raptor REQ-RAP-0019, raptor #110/#111). A touch check that fails or reports SNAPSHOT_STALE is refused with HOT_PATH_CHECK_UNAVAILABLE; the remedy is to rebuild the Raptor index (Rand Lee, 17:50). The whole dev/fix close hook, including the hot-path step, stays within the 2.5 s hook cap (NFR-ABD-0001).
- Evidence is a git sha or not_reproducible (REQ-ABT-0021). NotReproducible is accepted completion evidence in the dev/fix close flow: it closes the bead, the QA bead opens, and quality-mgr decides (REQ-ABD-0011; Rand's correction of 2 Dec 15:01).
- A refused or cancelled close is refused only while the caller still holds the claim (REQ-ABD-0016); every other state is accepted with the assignee kept (REQ-ABD-0017).
- The hook does not assign the next bead; each accept path triggers the phase's cron instead (REQ-ABD-0015, REQ-ABD-0017).
- Cited, not restated: applicability (REQ-ABL-0020), bd read failures (REQ-ABD-0005), no network calls (REQ-ABD-0006), refusal on any exception including REQUEST_INVALID (REQ-ABD-0007), the BEAD_NOT_CLOSED and INBOX_NOT_CLEAR fixes (REQ-ABT-0019, REQ-ABT-0020).
- QA close is a separate, later design; this record does not cover it.

### Rationale

Rejecting only what the caller can fix keeps closes from stalling while still forcing the evidence, the bead state and the inbox on the happy path. A role switch in the shared hook lets the QA handler be added later without touching the dev/fix handler. Keeping only evidence verification in the plugin removes three drifting copies of the flow. Every plugin needs the same fix-sha check, so it runs once in the shared flow instead of in each plugin. The hot-path step refuses at close because a refusal is the one signal an agent cannot ignore; it runs the touch check only when a changed file matches a pinned glob, so the normal close costs tens of milliseconds within the 2.5 s cap.

### Consequences

**Positive:**

- The dev/fix close flow has one implementation for atm-bd-lite and every extension profile.
- Every edge of the diagram maps to one REQ, so judge-jev and tests can check the code's match arms against it.
- A refused or cancelled close never stalls on a state outside the caller's control.
- A change to a pinned hot-path function cannot close unless the architect planned it as a performance bead and the close reports its benchmark.

**Negative:**

- A completed close with not_reproducible evidence carries no commit to verify; the QA bead and quality-mgr must decide what follows.
- BEAD_STILL_CLAIMED is a new ErrorId, so atm-bd-types needs a release before the handler can ship.
- Until atm-core 1.6.7+, an accepted close does not kick assignment of ready work; the phase's cron picks it up on its next tick.
- The PhaseProfile protocol gains a method, so every plugin must implement verify_dev_evidence.
- The shared flow runs git in the local repository on every fixed-sha close, so a git failure there refuses the close with GIT_UNAVAILABLE for every plugin; GIT_UNAVAILABLE is a new ErrorId (approved by ab-lead), so atm-bd-types needs a release before the code follows (bead abd-16d).
- The hot-path step adds three new ErrorIds, HOT_PATH_TOUCHED, HOT_PATH_BENCHMARK_MISSING and HOT_PATH_CHECK_UNAVAILABLE (approved by ab-lead), so atm-bd-types needs a release before the step ships.
- The step depends on Raptor's touch-check contract, owned by jj-lead; until that contract is amended and shipped, the step cannot run.
- A stale Raptor index or a failing touch check refuses the close with HOT_PATH_CHECK_UNAVAILABLE until the index is rebuilt.
- A phase whose profile supplies no base and whose phase file lacks `integration_branch` refuses every hot-path close with PHASE_CONFIG_INVALID; every profile without a base must set this optional shared field (REQ-ABT-0023).
- The benchmark line is checked for format only, so a close may report a worse result and still pass; review must read it.

### Alternatives Considered

#### Alternative 1: Per-plugin close hooks

**Description:**

Each plugin keeps its own task.close flow.

**Pros:**

- No change to the plugins today.

**Cons:**

- Three copies drift.

**Why Rejected:**

ADR-ABD-0002 puts the shared hook plumbing in atm_bd; only evidence verification differs.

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

Source: Rand Lee locked the dev/fix task.close design at 14:52 PT on 2 Dec 2026 (share/atm-bd/task-close-hook-dev.html, flow diagram in ADR-ABD-0003). arch-ai relayed: "evidence = git sha for now; ONE shared hook in atm_bd; the plugin supplies only evidence verification; task.close dispatches by role through an outer switch in atm_bd.hook.run, dev/fix handler first." Correction (Rand Lee, 2 Dec 2026 15:01 PT, relayed by arch-ai): "not_reproducible IS valid dev/fix evidence. It closes the bead, the QA bead opens, and quality-mgr decides." Contradictions with atm-bd-lite records are listed in the PR, not edited here. Ruling (Rand Lee, 3 Dec 2026 15:42, Q29): "the fix-sha git check moves into the shared close flow"; it runs as its own step after the evidence decodes and before the plugin's verify_dev_evidence, and plugins no longer verify the sha.

Hot-path step: design approved by Rand Lee at 16:22 on 3 Dec 2026 (share/sc-ai/hot-path-close-hook-design.md). The label `hot-path:<NFR-id>` and the benchmark line format `benchmark: <NFR-id> <metric>=<value> baseline=<value>` come from that design; HOT_PATH_TOUCHED and HOT_PATH_BENCHMARK_MISSING are approved by ab-lead. The step depends on Raptor's touch-check contract, owned by jj-lead (raptor REQ-RAP-0019, amended under raptor #110/#111): read-only, returns the touched pins as data, never exits non-zero for a touch, and refuses a stale index with SNAPSHOT_STALE. The diff base and its refusals are stated in Key Principles (arch-ai, 16:45, 17:05 and 17:25 on 3 Dec 2026; ab-lead for a `git merge-base` failure). Rand Lee approved these records at 17:50; ab-lead approved HOT_PATH_CHECK_UNAVAILABLE. Dependency: the fallback reads the phase's integration branch from the phase file. `integration_branch` is an optional shared PhaseConfig field (Rand Lee, 17:50 on 3 Dec 2026; REQ-ABT-0023), with the same name and meaning as the key atm-bd-lite already documents (plugins/atm-bd-lite/SKILL.md). A not_reproducible close has no fixed sha, so it skips the fix-sha check and with it the hot-path step.
