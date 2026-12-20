# Decision: atm-bd-lite bead graph with fix rounds, and the lite cron

**Status:** Proposed  
**Version:** 0.9.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-11  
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
- REQ-ABL-0039
- REQ-ABD-0060
- REQ-ABL-0044

**Architecture Decisions:**

- ADR-ABD-0003

### Context

The problem is how atm-bd-lite lays out the beads of a lite phase so that QA findings, their fix attempts and the sprints are ordered by bd itself, and how the lite cron moves work forward on that graph.

**Background:**

Forces: a QA verdict can list findings (REQ-ABL-0017), and some findings must stop their sprint while others only need fixing before the phase ends. bd 1.3.4 propagates blocking from a parent to its children (abd-39g), and bd refuses to close a parent bead that has an open child. A fix can fail QA, and each attempt must stay visible instead of reopening closed beads. Sprints run in order. A parent bead has no agent working it, so something must close it once its children are done. The lite cron must complete within ATM's cron limit of 30 s, and one live bd call can take 20 to 30 s; the bd cache is not usable (Rand Lee, 10 Dec 2026 18:44), so the cron must read bd live with as few calls as it can. An agent that finishes its only task should not idle until the next cron pass. atm-bd-lite keeps one tall stack with each dev or fix on its own layer, so landing depends on the top of that stack; an extension profile instead keeps one stack per wave and completes when the final wave completes. Agents close only the beads they work, so a QA agent must not close beads that belong to others.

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
- A blocking finding's bead blocks its sprint bead (REQ-ABL-0022); a non-blocking finding's bead is only a child of the phase bead and never blocks it, so the phase bead cannot close while it is open (REQ-ABL-0023).
- Each sprint bead is blocked by the previous sprint bead until that bead closes (REQ-ABL-0024).
- Each round's fix rN and qa rN beads are children of the finding bead, and qa rN is blocked by fix rN (REQ-ABL-0025).
- A failed fix, a qa rN bead closed with a FINDINGS QA verdict, gets round N+1 (fix rN+1, qa rN+1) under the same finding bead (REQ-ABL-0026).
- In one cron pass the lite cron calls atm_bd close_parents, which closes, bottom-up, every parent bead of the phase whose bead type the profile lists in close_types, that has no assignee, is not closed and whose children are all closed, and never closes a bead with no child (REQ-ABD-0060).
- A cron pass reads ready beads only with `bd ready -l phase-<phase> --exclude-label anchor -n 0 --json` (REQ-ABL-0044) and, inside close_parents, the phase's beads with one `bd list` of the same scope and one `bd close` per parent it closes (REQ-ABD-0060); it declares CRON_TIMEOUT_MS = 30000, which ATM enforces.
- Each cron pass then calls atm_bd assign_actions, which assigns every ready bead that has an assignee and no open ATM task to the bead's assignee (REQ-ABL-0039, REQ-ABL-0044), until that agent's open tasks (in progress plus assigned) number 2 times its roster task limit (`max_tasks` in the ATM roster, 1 when the roster gives none; a roster that cannot be read refuses the tick; a failed bd command refuses it naming the command and its fix, REQ-ABL-0045), in bd ready order (priority first, then id) per agent; an agent with a limit of 1 and only 1 open task still gets its next bead. The lite cron supplies only how each assignment is built: lite's stage-to-template map and the QA review target (REQ-ABL-0029).
- A QA agent closes only its own qa bead (REQ-ABL-0030).

### Rationale

bd already computes readiness from parent and blocks edges, so encoding the order in the graph lets `bd ready` and the lite cron drive work without a separate scheduler. Rounds keep each fix attempt and its QA result as separate closed beads. One bottom-up close pass over two phase-scoped bd reads keeps the bd calls per pass few, so it fits the cron's budget, and closes a finished chain in one run. Assigning every assignable bead, with a queue of 2 per agent, keeps each agent busy without waiting a cron cycle and recovers beads an earlier pass missed. Landing only on a green stack top avoids a land task the lead must refuse.

### Consequences

Superseded in part: The statements that each cron pass calls `bd ready` and that `close_parents` reads bd are superseded by REQ-ABL-0044 0.2.0 (Rand’s 18 Dec cron ruling, PR #498) and REQ-ABD-0060: ready is derived from one `bd list` per tick, and the rows are passed to `close_parents`.

**Positive:**

- Sprint order, blocking findings and fix-then-QA order are all enforced by bd readiness, with no scheduler state outside bd.
- A non-blocking finding holds the phase bead open as an open child without blocking its own fix beads, so the phase cannot deadlock on it.
- Every fix attempt and its QA result stay as their own beads, so a finding's history is readable from the graph.
- One cron pass closes a whole finished chain and assigns every assignable bead, so work moves on without waiting several runs, and an agent always has its next task queued.
- A cron pass's bd reads are fixed (one bd list, one bd close per parent it closes, then one bd ready), so tests check them deterministically with a recording reader, without wall-clock assertions.

**Negative:**

- A finding with many failed fixes grows a new pair of beads per round, so the graph gets larger.
- The lite cron reads bd live, so a slow bd call spends the pass's cron budget, and a pass that exceeds CRON_TIMEOUT_MS is killed by ATM and does nothing until the next pass.
- A phase bead cannot close while any non-blocking finding is open, and `bd dep list` of the phase bead does not show those findings; they appear only as its open children.
- An agent can hold 2 open tasks for each task its roster limit allows, so a reprioritized bead can wait behind those already assigned.
- The land assignment template (templates/land-assignment.xml.j2) merges the stack only after stack QA and CI pass, so a slow CI run delays landing.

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

Run phase-scoped bd commands in each cron pass instead of reading a bd cache.

**Pros:**

- Always current state.

**Cons:**

- Many bd commands per pass cost time inside the cron limit that ATM enforces.

**Why Rejected:**

Not rejected: this alternative is now the chosen design. It was first rejected in favour of reading the bd cache; Rand Lee's ruling of 10 Dec 2026 (18:44) found the bd cache (bd_cache_rs) not usable, so the cron reads bd live. It keeps the cost down with two phase-scoped reads, `bd ready` and `bd list` (REQ-ABL-0044), plus one bd close for each parent it closes (REQ-ABD-0060), instead of one bd command per bead.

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

Update 2026-12-11 (Rand Lee, 11 Dec 2026 09:28 and 09:31 PT): auto-close closes only parents with no assignee and only the bead types the plugin lists in its profile's close_types; the stage-label and land-CI rules were "overspecing". "This should be a single function in atm-bd, not everyone copy redundant code": the lite cron calls atm_bd close_parents (REQ-ABD-0060) and has no close code of its own. Per Rand Lee 09:35 PT (relayed by the coordinator), dispatch also moved into atm_bd assign_actions, which the lite cron calls after bd ready. This replaces the stage-label rule of version 0.9.0 below. Version 0.9.0 (Rand Lee, 5 Dec 2026, relayed by hex-lead and ab-lead (abd-1ua.83)), verbatim: "closing wave if every bead is closed would be fine. If beads still open, or beads of a type known to carry tasks shouldn't auto close." A bead with a stage label carries a task and is left to its worker; the close pass closes only a parent bead with no stage label. Version 0.8.0 (Rand Lee, 5 Dec 2026, relayed by hex-lead and ab-lead, abd-1ua.76): the cap is 2 times the agent's max open tasks, "set by roster limit" (dev 1, so 2; qa and sanity 3, so 6); this replaces the flat cap of 2 and the uncapped set (REQ-ABD-0034, retired). Version note (abd-1ua.74): follows Rand Lee's cron design (cron-design.html, locked), sections 2 and 3. Source: Rand Lee, 2 Dec 2026 16:08 PT, locked: "Lite graph with fix rounds: a finding is a child of the phase bead. A blocking finding -> the sprint is blocked-by it; a non-blocking finding -> the phase is blocked-by it. Each finding holds child beads fix rN and qa rN (qa rN blocked-by fix rN). A failed fix gets a new round (fix rN+1, qa rN+1) under the same finding. Each sprint is blocked by the previous sprint until that sprint closes. Lite cron: in one pass, close every bead with no open children, bottom-up, reading the bd CACHE (2.5 s budget); then 'atm task assign' the beads that were released. QA closes only its own bead." Ruling, Rand Lee, 2 Dec 2026 16:58 PT: the cron budget is ATM's cron limit; the lite cron declares CRON_TIMEOUT_MS = 30000; the whole tick, as ATM runs it, completes within the declared CRON_TIMEOUT_MS; ATM enforces it (run killed -> ATM_HOOK_TIMEOUT, per ADR-069); tested against a fixture cache of a stated size. 'No open children' means parent beads whose children are all closed, never a leaf; a failed fix is a qa rN closed with FINDINGS. Ruling, Rand Lee, 3 Dec 2026 15:42 (Q32): "cron assigns every ready bead to the agent named in the bead, up to 2 queued tasks per agent; don't skip an agent that has only 1 task (otherwise it waits a whole cron cycle after finishing); per agent, assign in priority order. LAND is assigned when top-of-stack CI is green. Note: atm-bd-lite has a tall stack with every dev/fix on its own layer; an extension profile has one stack per wave and completes when the FINAL wave completes. 30 s: ATM's cron limit is 30 s; plan the work so slow bd calls (20-30 s) don't hurt us, i.e. the cron pass works from the bd cache." This replaces assigning only the beads a pass released. Ruling, Rand Lee, 3 Dec 2026 18:00, relayed by arch-ai: the assignment pass is profile-agnostic in atm_bd (REQ-ABD-0030), so a profile with no cron of its own, such as an extension profile in sc-runtime phase-g, gets the same rule; queued tasks are tasks in state `ASSIGNED` (Q31, approved by arch-ai). Ruling, Rand 18:09 via arch-ai 18:32: the cap counts open tasks, in progress plus assigned, which replaces Q31. Ruling, arch-ab 15:19, 4 Dec 2026, agreeing with ab-lead (abd-pz6): a non-blocking finding becomes a child of the phase bead, not a blocker of it. bd 1.3.4 propagates blocking from a parent to its children (tested in abd-39g), so a non-blocking finding that blocks the phase also blocks its own fix, which sits under the phase, and the phase deadlocks; bd refuses to close a parent with an open child, so the phase still cannot close while the fix is open. This replaces "a non-blocking finding -> the phase is blocked-by it" in the 2 Dec quote.
