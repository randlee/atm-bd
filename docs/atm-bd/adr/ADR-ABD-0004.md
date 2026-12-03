# Decision: atm-bd-lite bead graph with fix rounds, and the lite cron

**Status:** Proposed  
**Version:** 0.1.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  
**Decision Date:** 2026-12-02  

---

## ADR-ABD-0004: atm-bd-lite bead graph with fix rounds, and the lite cron

**Status:** Proposed  

### Related Documents

**Requirements:**

- REQ-ABL-0022
- REQ-ABL-0023
- REQ-ABL-0024
- REQ-ABL-0025
- REQ-ABL-0026
- REQ-ABL-0027
- REQ-ABL-0028
- REQ-ABL-0029
- REQ-ABL-0030
- REQ-ABL-0017
- REQ-ABL-0018
- REQ-ABD-0008

**Architecture Decisions:**

- ADR-ABD-0003

### Context

The problem is how atm-bd-lite lays out the beads of a lite phase so that QA findings, their fix attempts and the sprints are ordered by bd itself, and how the lite cron moves work forward on that graph.

**Background:**

Forces: a QA verdict can list findings (REQ-ABL-0017), and some findings must stop their sprint while others only need fixing before the phase ends. A fix can fail QA, and each attempt must stay visible instead of reopening closed beads. Sprints run in order. A parent bead has no agent working it, so something must close it once its children are done. The lite cron must complete within ATM's cron limit, so it reads the bd cache instead of running bd commands. Agents close only the beads they work, so a QA agent must not close beads that belong to others.

**Problem Statement:**

Which parent and blocks edges does the lite graph use for findings, fix rounds and sprints, and what does the lite cron do on each pass?

### Decision

Rand Lee's locked design (2 Dec 2026 16:08 PT). Solid edges are bd parent edges (child of); dashed edges are bd blocks edges, drawn from the blocker to the bead it blocks.

```mermaid
flowchart BT
  phase["phase bead"]
  s1["sprint 1 bead"]
  s2["sprint 2 bead"]
  fb["finding bead (blocking finding)"]
  fn["finding bead (non-blocking finding)"]
  f1["fix r1"]
  q1["qa r1"]
  f2["fix r2"]
  q2["qa r2"]
  fb -->|"child of"| phase
  fn -->|"child of"| phase
  fb -.->|"blocks"| s1
  fn -.->|"blocks"| phase
  s1 -.->|"blocks until closed"| s2
  f1 -->|"child of"| fb
  q1 -->|"child of"| fb
  f1 -.->|"blocks"| q1
  q1 -.->|"failed fix: new round"| f2
  f2 -->|"child of"| fb
  q2 -->|"child of"| fb
  f2 -.->|"blocks"| q2
```

**Key Principles:**

- A finding bead is a child of the phase bead (REQ-ABL-0022).
- A blocking finding's bead blocks its sprint bead (REQ-ABL-0022); a non-blocking finding's bead blocks the phase bead (REQ-ABL-0023).
- Each sprint bead is blocked by the previous sprint bead until that bead closes (REQ-ABL-0024).
- Each round's fix rN and qa rN beads are children of the finding bead, and qa rN is blocked by fix rN (REQ-ABL-0025).
- A failed fix, a qa rN bead closed with a FINDINGS QA verdict, gets round N+1 (fix rN+1, qa rN+1) under the same finding bead (REQ-ABL-0026).
- In one cron pass the lite cron closes every parent bead whose children are all closed, bottom-up, and never closes a bead with no child (REQ-ABL-0027), reading beads through the Cache adapter (REQ-ABD-0008) and completing within the declared CRON_TIMEOUT_MS of 30000 that ATM enforces (REQ-ABL-0028), then runs `atm task assign` for each bead it released (REQ-ABL-0029).
- A QA agent closes only its own qa bead (REQ-ABL-0030).

### Rationale

bd already computes readiness from parent and blocks edges, so encoding the order in the graph lets `bd ready` and the lite cron drive work without a separate scheduler. Rounds keep each fix attempt and its QA result as separate closed beads. One bottom-up close pass over the bd cache fits the cron's budget and closes a finished chain in one run.

### Consequences

**Positive:**

- Sprint order, blocking findings and fix-then-QA order are all enforced by bd readiness, with no scheduler state outside bd.
- Every fix attempt and its QA result stay as their own beads, so a finding's history is readable from the graph.
- One cron pass closes a whole finished chain and assigns the released beads, so work moves on without waiting several runs.

**Negative:**

- A finding with many failed fixes grows a new pair of beads per round, so the graph gets larger.
- The lite cron reads the bd cache, so a pass can act on state that is slightly stale until the cache refreshes.
- Non-blocking findings block the phase bead, so a phase cannot close while any non-blocking finding is open.

### Alternatives Considered

#### Alternative 1: Reopen the fix bead on a failed fix

**Description:**

Keep one fix bead and one qa bead per finding and reopen them when QA fails the fix.

**Pros:**

- Fewer beads.

**Cons:**

- Closed beads reopen, so the history of each attempt is lost.

**Why Rejected:**

Rand's design gives a failed fix a new round (fix rN+1, qa rN+1) under the same finding.

#### Alternative 2: Findings as children of the sprint bead

**Description:**

Put each finding bead under the sprint bead whose QA found it.

**Pros:**

- A finding sits next to the work it came from.

**Cons:**

- A non-blocking finding would hold its sprint open as an open child.

**Why Rejected:**

A finding is a child of the phase bead; only a blocking finding blocks the sprint.

#### Alternative 3: Query bd live in the cron

**Description:**

Run bd commands in each cron pass instead of reading the bd cache.

**Pros:**

- Always current state.

**Cons:**

- Many bd commands per pass cost time inside the cron limit that ATM enforces.

**Why Rejected:**

The cron reads beads only through the Cache adapter (REQ-ABD-0008).

#### Alternative 4: QA agents close parent beads

**Description:**

Let the QA agent close the finding and sprint beads when its verdict passes.

**Pros:**

- No cron close pass needed.

**Cons:**

- QA would close beads it does not own, and parents with several children would close early or late.

**Why Rejected:**

QA closes only its own bead; the lite cron closes parent beads.

### Implementation

Source: Rand Lee, 2 Dec 2026 16:08 PT, locked: "Lite graph with fix rounds: a finding is a child of the phase bead. A blocking finding -> the sprint is blocked-by it; a non-blocking finding -> the phase is blocked-by it. Each finding holds child beads fix rN and qa rN (qa rN blocked-by fix rN). A failed fix gets a new round (fix rN+1, qa rN+1) under the same finding. Each sprint is blocked by the previous sprint until that sprint closes. Lite cron: in one pass, close every bead with no open children, bottom-up, reading the bd CACHE (2.5 s budget); then 'atm task assign' the beads that were released. QA closes only its own bead." Ruling, Rand Lee, 2 Dec 2026 16:58 PT: the cron budget is ATM's cron limit; the lite cron declares CRON_TIMEOUT_MS = 30000; the whole tick, as ATM runs it, completes within the declared CRON_TIMEOUT_MS; ATM enforces it (run killed -> ATM_HOOK_TIMEOUT, per ADR-069); tested against a fixture cache of a stated size. 'No open children' means parent beads whose children are all closed, never a leaf; a failed fix is a qa rN closed with FINDINGS.