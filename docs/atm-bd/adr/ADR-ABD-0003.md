# Decision: Dev/fix task.close flow in the shared atm_bd hook

**Status:** Proposed  
**Version:** 0.2.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  
**Decision Date:** 2026-12-02  

---

## ADR-ABD-0003: Dev/fix task.close flow in the shared atm_bd hook

**Status:** Proposed  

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
- REQ-ABL-0015
- REQ-ABL-0016
- REQ-ABL-0017
- REQ-ABL-0020

**Architecture Decisions:**

- ADR-ABD-0002

### Context

The problem is how the shared task.close hook decides a dev or fix close: which close outcomes it accepts, which it refuses, in what order it checks, and which part a plugin owns.

**Background:**

Forces: atm-bd-lite, hexide-bd-lite and hexide-bd-swarm each need the same close flow and differ only in the evidence they verify (ADR-ABD-0002 puts the shared plumbing in atm_bd). A refusal blocks the agent, so the hook must reject only what the caller can fix, or a close stalls. Evidence must be typed data, never parsed close-reason text (REQ-ABT-0021). Ownership is already checked at task.assign and task.start (REQ-ABL-0014), not at close. atm-core cannot yet trigger the phase's cron from a hook reply; that arrives with atm-core 1.6.7+.

**Problem Statement:**

How does the one shared task.close hook answer a dev or fix close for every bead status and close outcome, and what does each plugin supply?

### Decision

task.close dispatches by bead role through an outer switch in atm_bd.hook.run (REQ-ABD-0009); the dev/fix close handler is the first handler. The handler follows this flow, copied from Rand's locked design; each edge and decision has one REQ.

```mermaid
flowchart TD
  req["Typed request, this phase's dev/fix bead"] --> match["Match task_op.outcome"]
  match --> completed["completed"]
  match --> returned["refused | cancelled"]
  completed --> evidence["Evidence decodes?<br/>Typed, git sha"]
  evidence --> plugin["Plugin verifies<br/>lite: + stack evidence"]
  plugin --> closed["Bead closed?<br/>No: reject, remedy"]
  closed --> inbox["Inbox clear?<br/>No: reject, nag"]
  inbox --> accept1["Accept"]
  returned --> claim["Caller still holds claim?<br/>Yes: reject, set bead open"]
  claim --> accept2["Accept<br/>Assignee kept; lead may reassign"]
  future["After atm-core 1.6.7+<br/>Accept adds cron.trigger"]
  style plugin stroke-dasharray: 4 3
```

Not shown in the diagram: a request that fails to parse is refused (`REQUEST_INVALID`); a task that is not this phase's dev/fix bead is `not-applicable`; a QA bead goes to the QA close design.

**Key Principles:**

- One shared handler, task_close(req, bead, profile, inbox), lives in atm_bd; the plugin supplies only verify_dev_evidence(req, bead) (REQ-ABD-0012). hexide-bd verifies the fix sha; atm-bd-lite verifies the fix sha plus its stack evidence, in the shape of the atm-bd-types Layer.
- A completed close runs four checks in order (REQ-ABD-0010): evidence decodes as a git sha (REQ-ABD-0011), the plugin verifies it (REQ-ABD-0012), the bead is closed (REQ-ABD-0013), the inbox is clear (REQ-ABD-0014); then it is accepted (REQ-ABD-0015).
- Evidence is a git sha or not_reproducible (REQ-ABT-0021). NotReproducible is accepted completion evidence in the dev/fix close flow: it closes the bead, the QA bead opens, and quality-mgr decides (REQ-ABD-0011; Rand's correction of 2 Dec 15:01).
- A refused or cancelled close is refused only while the caller still holds the claim (REQ-ABD-0016); every other state is accepted with the assignee kept (REQ-ABD-0017).
- The hook does not assign the next bead. After atm-core 1.6.7+ the accept paths add a cron.trigger action; that change needs its own record.
- Cited, not restated: applicability (REQ-ABL-0020), bd read failures (REQ-ABD-0005), no network calls (REQ-ABD-0006), refusal on any exception including REQUEST_INVALID (REQ-ABD-0007), the BEAD_NOT_CLOSED and INBOX_NOT_CLEAR fixes (REQ-ABT-0019, REQ-ABT-0020).
- QA close is a separate, later design; this record does not cover it.

### Rationale

Rejecting only what the caller can fix keeps closes from stalling while still forcing the evidence, the bead state and the inbox on the happy path. A role switch in the shared hook lets the QA handler be added later without touching the dev/fix handler. Keeping only evidence verification in the plugin removes three drifting copies of the flow.

### Consequences

**Positive:**

- The dev/fix close flow has one implementation for atm-bd-lite, hexide-bd-lite and hexide-bd-swarm.
- Every edge of the diagram maps to one REQ, so judge-jev and tests can check the code's match arms against it.
- A refused or cancelled close never stalls on a state outside the caller's control.

**Negative:**

- A completed close with not_reproducible evidence carries no commit to verify; the QA bead and quality-mgr must decide what follows.
- BEAD_STILL_CLAIMED is a new ErrorId, so atm-bd-types needs a release before the handler can ship.
- Until atm-core 1.6.7+, an accepted close does not kick assignment of ready work; the phase's cron picks it up on its next tick.
- The PhaseProfile protocol gains a method, so every plugin must implement verify_dev_evidence.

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

### Implementation

Source: Rand Lee locked the dev/fix task.close design at 14:52 PT on 2 Dec 2026 (share/atm-bd/task-close-hook-dev.html, flow diagram in ADR-ABD-0003). arch-ai relayed: "evidence = git sha for now; ONE shared hook in atm_bd; the plugin supplies only evidence verification; task.close dispatches by role through an outer switch in atm_bd.hook.run, dev/fix handler first." Correction (Rand Lee, 2 Dec 2026 15:01 PT, relayed by arch-ai): "not_reproducible IS valid dev/fix evidence. It closes the bead, the QA bead opens, and quality-mgr decides." Contradictions with atm-bd-lite records are listed in the PR, not edited here.