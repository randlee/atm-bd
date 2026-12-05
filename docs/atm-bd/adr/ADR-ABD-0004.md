# Decision: atm-bd-lite bead graph with fix rounds, and the lite cron

**Status:** Proposed  
**Version:** 0.6.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-04  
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
- REQ-ABL-0031
- REQ-ABL-0017
- REQ-ABL-0018
- REQ-ABD-0008
- REQ-ABD-0030
- REQ-ABD-0031

**Architecture Decisions:**

- ADR-ABD-0003

### Context

The problem is how atm-bd-lite lays out the beads of a lite phase so that QA findings, their fix attempts and the sprints are ordered by bd itself, and how the lite cron moves work forward on that graph.

The following Mermaid diagram records the atm-bd-lite portion of Rand's cron design. It leaves unresolved behavior outside the diagram until Rand rules on the open questions listed in that source.

```mermaid
flowchart TD
  start["atm-bd-lite cron tick"] --> cache["Open phase cache"]
  cache --> read{"Cache available and one list succeeds?"}
  read -->|no| report_read["Report cache read failure; stop"]
  read -->|yes| close["Close eligible parents bottom-up; never close a leaf"]
  close --> roster{"Roster available?"}
  roster -->|no| report_roster["Report roster failure; finish with close results"]
  roster -->|yes| assign["Run assignment pass on the same bead list, using successful closes"]
  assign --> eligible{"Bead ready, unassigned, below cap, and builder accepts it?"}
  eligible -->|no| next["Skip bead"]
  eligible -->|yes| stage{"Lite stage?"}
  stage -->|dev or fix| dev["Build assignment from dev template"]
  stage -->|qa| qa["Build assignment with review target for its dev layer"]
  stage -->|land| land{"Top layer recorded and its CI passes?"}
  stage -->|other| next
  land -->|yes| land_task["Build assignment for top layer"]
  land -->|pending or mismatched head| next
  land -->|failing| report_ci["Report top-layer CI failure"]
  qa --> layer{"Repo and QA layer are recorded?"}
  layer -->|yes| emit["Emit assignment"]
  layer -->|no| report_layer["Report missing review configuration"]
  dev --> template{"Required template configured?"}
  template -->|yes| emit
  template -->|no| report_template["Report missing policy template"]
  land_task --> template
  emit --> next
  finish["Return close, assignment, and report actions"]
  next --> finish
```

Open questions from Rand's design that affect shared cron semantics remain unresolved: which ATM task states count toward the cap, whether the cap is shared or per profile, whether the close pass also requires no open blockers, and the lite profile's self-stop behavior. The diagram shows only the sourced lite flow and does not choose answers to those questions.

**Background:**

Forces: a QA verdict can list findings (REQ-ABL-0017), and some findings must stop their sprint while others only need fixing before the phase ends. bd 1.3.4 propagates blocking from a parent to its children (abd-39g), and bd refuses to close a parent bead that has an open child. A fix can fail QA, and each attempt must stay visible instead of reopening closed beads. Sprints run in order. A parent bead has no agent working it, so something must close it once its children are done. The lite cron must complete within ATM's cron limit of 30 s, and one live bd call can take 20 to 30 s, so it reads the bd cache instead of running bd commands. An agent that finishes its only task should not idle until the next cron pass. atm-bd-lite keeps one tall stack with each dev or fix on its own layer, so landing depends on the top of that stack; an extension profile instead keeps one stack per wave and completes when the final wave completes. Agents close only the beads they work, so a QA agent must not close beads that belong to others.

**Problem Statement:**

Which parent and blocks edges does the lite graph use for findings, fix rounds and sprints, and what does the lite cron do on each pass?

### Decision

Rand Lee's locked design (2 Dec 2026 16:08 PT). Edge labels distinguish bd parent edges (child of) from bd blocks edges, drawn from the blocker to the bead it blocks.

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
  fb -->|child of| phase
  fn -->|child of| phase
  fb -->|blocks| s1
  s1 -->|blocks until closed| s2
  f1 -->|child of| fb
  q1 -->|child of| fb
  f1 -->|blocks| q1
  q1 -->|failed fix: new round| f2
  f2 -->|child of| fb
  q2 -->|child of| fb
  f2 -->|blocks| q2
```

**Key Principles:**

- A finding bead is a child of the phase bead (REQ-ABL-0022).
- A blocking finding's bead blocks its sprint bead (REQ-ABL-0022); a non-blocking finding's bead is only a child of the phase bead and never blocks it, so the phase bead cannot close while it is open (REQ-ABL-0023).
- Each sprint bead is blocked by the previous sprint bead until that bead closes (REQ-ABL-0024).
- Each round's fix rN and qa rN beads are children of the finding bead, and qa rN is blocked by fix rN (REQ-ABL-0025).
- A failed fix, a qa rN bead closed with a FINDINGS QA verdict, gets round N+1 (fix rN+1, qa rN+1) under the same finding bead (REQ-ABL-0026).
- In one cron pass the lite cron closes every parent bead whose children are all closed and that has no open blocker, bottom-up, and never closes a bead with no child, by calling atm_bd's shared close pass, which any profile's cron can call (REQ-ABD-0031, REQ-ABL-0027).
- A cron pass reads beads only through the Cache adapter (REQ-ABD-0008), with one list() call of the phase, so its work is bounded by the phase's size, not by bd's speed; it declares CRON_TIMEOUT_MS = 30000, which ATM enforces (REQ-ABL-0028).
- Each cron pass then calls atm_bd's shared assignment pass, which any profile's cron can call (REQ-ABD-0030): it assigns every open bead whose blockers are all closed, that has no open ATM task and that the dispatch gate does not hold (REQ-ABD-0032) to the bead's assignee, until that agent holds 2 open tasks (in progress plus assigned) unless its role is in the profile's uncapped set (REQ-ABD-0034), in priority order per agent; an agent with only 1 open task still gets its next bead. The lite cron supplies only how each assignment is built: lite's stage-to-template map and the QA review target (REQ-ABL-0029).
- A land bead is assigned only when the CI checks of the top stack layer's head pass (REQ-ABL-0031).
- A QA agent closes only its own qa bead (REQ-ABL-0030).

### Rationale

bd already computes readiness from parent and blocks edges, so encoding the order in the graph lets `bd ready` and the lite cron drive work without a separate scheduler. Rounds keep each fix attempt and its QA result as separate closed beads. One bottom-up close pass over the bd cache fits the cron's budget and closes a finished chain in one run. Assigning every assignable bead, with a queue of 2 per agent, keeps each agent busy without waiting a cron cycle and recovers beads an earlier pass missed. Landing only on a green stack top avoids a land task the lead must refuse.

### Consequences

**Positive:**

- Sprint order, blocking findings and fix-then-QA order are all enforced by bd readiness, with no scheduler state outside bd.
- A non-blocking finding holds the phase bead open as an open child without blocking its own fix beads, so the phase cannot deadlock on it.
- Every fix attempt and its QA result stay as their own beads, so a finding's history is readable from the graph.
- One cron pass closes a whole finished chain and assigns every assignable bead, so work moves on without waiting several runs, and an agent always has its next task queued.
- A cron pass's work is bounded by the bd cache's size, so tests check it deterministically, without wall-clock assertions.

**Negative:**

- A finding with many failed fixes grows a new pair of beads per round, so the graph gets larger.
- The lite cron reads the bd cache, so a pass can act on state that is slightly stale until the cache refreshes.
- A phase bead cannot close while any non-blocking finding is open, and `bd dep list` of the phase bead does not show those findings; they appear only as its open children.
- An agent can hold 2 open tasks, so a reprioritized bead can wait behind one already assigned.
- A land bead waits for the stack top's CI, so a slow CI run delays landing by at least one cron pass.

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

#### Alternative 3: A non-blocking finding blocks the phase bead

**Description:**

Add a blocks edge from each non-blocking finding bead to the phase bead.

**Pros:**

- `bd dep list` of the phase bead lists every open non-blocking finding.

**Cons:**

- bd propagates blocking from a parent to its children (abd-39g), so the finding blocks its own fix beads under the phase bead and the phase deadlocks.

**Why Rejected:**

Ruling, arch-ab 15:19, 4 Dec 2026: the finding is a child of the phase bead, not a blocker of it.

#### Alternative 4: Query bd live in the cron

**Description:**

Run bd commands in each cron pass instead of reading the bd cache.

**Pros:**

- Always current state.

**Cons:**

- Many bd commands per pass cost time inside the cron limit that ATM enforces.

**Why Rejected:**

The cron reads beads only through the Cache adapter (REQ-ABD-0008).

#### Alternative 5: QA agents close parent beads

**Description:**

Let the QA agent close the finding and sprint beads when its verdict passes.

**Pros:**

- No cron close pass needed.

**Cons:**

- QA would close beads it does not own, and parents with several children would close early or late.

**Why Rejected:**

QA closes only its own bead; the lite cron closes parent beads.

#### Alternative 6: Assign only the beads a pass released

**Description:**

Each cron pass assigns only the beads its own closes released.

**Pros:**

- A pass assigns few beads.

**Cons:**

- A bead released by an agent's close, or missed by an earlier pass, is never assigned.

**Why Rejected:**

Rand's ruling of 3 Dec 2026 15:42: the cron assigns every ready bead.

#### Alternative 7: Assign only to an agent with no task

**Description:**

Skip any agent that already holds an ATM task.

**Pros:**

- Each agent holds one task at a time.

**Cons:**

- An agent that finishes its only task idles for a whole cron cycle.

**Why Rejected:**

Rand's ruling of 3 Dec 2026 15:42: up to 2 tasks per agent (open tasks, in progress plus assigned, per Rand 18:09 via arch-ai 18:32), and an agent with only 1 task is not skipped.

### Implementation

Source: Rand Lee, 2 Dec 2026 16:08 PT, locked: "Lite graph with fix rounds: a finding is a child of the phase bead. A blocking finding -> the sprint is blocked-by it; a non-blocking finding -> the phase is blocked-by it. Each finding holds child beads fix rN and qa rN (qa rN blocked-by fix rN). A failed fix gets a new round (fix rN+1, qa rN+1) under the same finding. Each sprint is blocked by the previous sprint until that sprint closes. Lite cron: in one pass, close every bead with no open children, bottom-up, reading the bd CACHE (2.5 s budget); then 'atm task assign' the beads that were released. QA closes only its own bead." Ruling, Rand Lee, 2 Dec 2026 16:58 PT: the cron budget is ATM's cron limit; the lite cron declares CRON_TIMEOUT_MS = 30000; the whole tick, as ATM runs it, completes within the declared CRON_TIMEOUT_MS; ATM enforces it (run killed -> ATM_HOOK_TIMEOUT, per ADR-069); tested against a fixture cache of a stated size. 'No open children' means parent beads whose children are all closed, never a leaf; a failed fix is a qa rN closed with FINDINGS. Ruling, Rand Lee, 3 Dec 2026 15:42 (Q32): "cron assigns every ready bead to the agent named in the bead, up to 2 queued tasks per agent; don't skip an agent that has only 1 task (otherwise it waits a whole cron cycle after finishing); per agent, assign in priority order. LAND is assigned when top-of-stack CI is green. Note: atm-bd-lite has a tall stack with every dev/fix on its own layer; an extension profile has one stack per wave and completes when the FINAL wave completes. 30 s: ATM's cron limit is 30 s; plan the work so slow bd calls (20-30 s) don't hurt us, i.e. the cron pass works from the bd cache." This replaces assigning only the beads a pass released. Ruling, Rand Lee, 3 Dec 2026 18:00, relayed by arch-ai: the assignment pass is profile-agnostic in atm_bd (REQ-ABD-0030), so a profile with no cron of its own, such as an extension profile in sc-runtime phase-g, gets the same rule; queued tasks are tasks in state `ASSIGNED` (Q31, approved by arch-ai). Ruling, Rand 18:09 via arch-ai 18:32: the cap counts open tasks, in progress plus assigned, which replaces Q31. Ruling, arch-ab 15:19, 4 Dec 2026, agreeing with ab-lead (abd-pz6): a non-blocking finding becomes a child of the phase bead, not a blocker of it. bd 1.3.4 propagates blocking from a parent to its children (tested in abd-39g), so a non-blocking finding that blocks the phase also blocks its own fix, which sits under the phase, and the phase deadlocks; bd refuses to close a parent with an open child, so the phase still cannot close while the fix is open. This replaces "a non-blocking finding -> the phase is blocked-by it" in the 2 Dec quote.
