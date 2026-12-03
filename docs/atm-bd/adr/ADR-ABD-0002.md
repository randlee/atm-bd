# Decision: One shared atm_bd Python package for hooks, cron and start/stop

**Status:** Approved  
**Version:** 0.1.1  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  
**Decision Date:** 2026-12-02  

---

## ADR-ABD-0002: One shared atm_bd Python package for hooks, cron and start/stop

**Status:** Approved  

### Related Documents

**Requirements:**

- REQ-ABD-0001
- REQ-ABD-0002
- REQ-ABD-0003
- REQ-ABD-0004
- REQ-ABD-0005
- REQ-ABD-0006
- REQ-ABD-0007
- REQ-ABD-0008
- REQ-ABT-0023
- REQ-ABL-0018
- REQ-ABL-0019
- REQ-ABL-0020
- REQ-ABL-0028

**Architecture Decisions:**

- ADR-ABD-0001

### Context

Three implementations of the same ATM hook and cron plumbing (atm-bd-orchestration, atm-bd-lite and hexide-lite) are drifting apart: each reads the hook envelope, decides applicability, reads beads, checks the inbox and builds the reply in its own way, and a fix in one does not carry to the others.

**Background:**

Forces: atm-bd-types already supplies the typed HookRequest and HookReply and pure validation through its Rust wheel, but a Python fix must not need a Rust rebuild. A hook acts on one bead under a 2.5 s timeout; cron reads many beads and must complete within the CRON_TIMEOUT_MS it declares (30000 ms for the lite cron, REQ-ABL-0028), which ATM enforces. The bd cache can lag the journal by up to 60 s. Beads and code can live in different repos (abd-fht), and worktrees share the main repo's object database. abd-dwb and hxd-b39 found no identical functions across the repos, only shared responsibilities.

**Problem Statement:**

Where does the shared hook, cron and start/stop plumbing live, how is it split into modules, and how do hooks and cron read beads and git?

### Decision

atm-bd ships one pure-Python package, `atm_bd`, at `python/atm_bd/`, as its own wheel `atm-bd` with the console script `atm-bd`. It depends on atm-bd-types for types and pure validation.

**Key Principles:**

- Plugins (atm-bd-lite, hexide-lite and orchestration's profiles) hold only policy; plumbing lives only in `atm_bd`.
- `atm_bd.hook.run(policy)` reads the request, runs the applicability check (REQ-ABL-0020), calls the policy and writes the reply; any exception becomes a refusal carrying the standard error (REQ-ABD-0007).
- `atm_bd.phase` loads the phase config through the Rust parser (REQ-ABT-0023) and gives the task's phase and the main repo; `atm_bd.applies` holds the one applicability rule (REQ-ABL-0020).
- `atm_bd.beads` defines the read port `BeadReader` with two adapters: hooks read through the live `BdCli` under the 2.5 s timeout, and cron reads through `Cache` (REQ-ABD-0008). A bd read failure is refused with one error id and a retry remedy, never not-applicable (REQ-ABD-0005).
- `atm_bd.git` runs `sha_exists` and `merge-base` locally in the main repo; no hook fetches (REQ-ABD-0006).
- `atm_bd.owner` holds the parent-chain walk, called only by task.assign; `atm_bd.atm` registers and disables hooks and cron per (team, phase, hook) (REQ-ABL-0018, REQ-ABL-0019); `atm_bd.profile` holds the PhaseProfile protocol (REQ-ABD-0004); `atm_bd.cli` provides `atm-bd start` and `atm-bd stop` (REQ-ABD-0001..0003).
- Out of the package: assigning the next ready bead, the roster role check, dev-level and difficulty checks, and per-plugin policy.

### Rationale

One package removes three drifting copies, so a fix lands once. A separate pure-Python wheel lets a Python fix ship without a Rust rebuild, while the Rust wheel keeps the types and validation. Live bd reads suit a hook, which acts on one bead and must not see a lagging cache; the cache suits cron, which reads many beads in about 2 s. Local git calls are enough because worktrees share the main repo's objects and the agent pushes before closing, and they keep a hook inside its timeout.

### Consequences

**Positive:**

- Hook, cron and start/stop plumbing has one implementation, and atm-bd-lite, hexide-lite and orchestration each delete their copy.
- A Python fix ships without rebuilding the Rust wheel.
- Hooks see current bead state rather than a cache up to 60 s behind.
- No hook depends on the network.

**Negative:**

- Plugins gain a dependency on the `atm-bd` wheel, and a breaking change in `atm_bd` reaches every plugin.
- Two wheels must be released and kept compatible.
- A busy bd database (dolt's workspace gate) blocks a hook until the agent retries.
- A local merge-base sees only commits present in the main repo's objects, so an unpushed or unfetched branch is refused.

### Alternatives Considered

#### Alternative 1: Keep per-plugin code

**Description:**

Each repo keeps its own hook and cron plumbing.

**Pros:**

- N
- o
-  
- c
- r
- o
- s
- s
- -
- r
- e
- p
- o
-  
- d
- e
- p
- e
- n
- d
- e
- n
- c
- y
- .

**Cons:**

- T
- h
- r
- e
- e
-  
- c
- o
- p
- i
- e
- s
-  
- d
- r
- i
- f
- t
- ;
-  
- f
- i
- x
- e
- s
-  
- d
- o
-  
- n
- o
- t
-  
- c
- a
- r
- r
- y
- .

**Why Rejected:**

It is the drift #1029 exists to remove.

#### Alternative 2: Put the module in the Rust wheel

**Description:**

Ship the Python plumbing inside atm-bd-types.

**Pros:**

- O
- n
- e
-  
- w
- h
- e
- e
- l
-  
- t
- o
-  
- i
- n
- s
- t
- a
- l
- l
- .

**Cons:**

- E
- v
- e
- r
- y
-  
- P
- y
- t
- h
- o
- n
-  
- f
- i
- x
-  
- n
- e
- e
- d
- s
-  
- a
-  
- R
- u
- s
- t
-  
- r
- e
- b
- u
- i
- l
- d
- ;
-  
- t
- h
- e
-  
- R
- u
- s
- t
-  
- s
- i
- d
- e
-  
- m
- u
- s
- t
-  
- s
- t
- a
- y
-  
- p
- u
- r
- e
- .

**Why Rejected:**

A Python fix must not need a Rust rebuild.

#### Alternative 3: Hooks read the bd cache only

**Description:**

As #1029 first proposed, hooks never call live bd.

**Pros:**

- O
- n
- e
-  
- r
- e
- a
- d
- e
- r
-  
- f
- o
- r
-  
- h
- o
- o
- k
- s
-  
- a
- n
- d
-  
- c
- r
- o
- n
- .

**Cons:**

- T
- h
- e
-  
- c
- a
- c
- h
- e
-  
- c
- a
- n
-  
- l
- a
- g
-  
- t
- h
- e
-  
- j
- o
- u
- r
- n
- a
- l
-  
- b
- y
-  
- u
- p
-  
- t
- o
-  
- 6
- 0
-  
- s
- .

**Why Rejected:**

A hook acts on one bead within 2.5 s and must see its current state; arch-ai chose live reads for hooks.

#### Alternative 4: Fetch before merge-base in hooks

**Description:**

Keep today's git fetch in atm-bd-lite's git_ancestor.

**Pros:**

- S
- e
- e
- s
-  
- b
- r
- a
- n
- c
- h
- e
- s
-  
- p
- u
- s
- h
- e
- d
-  
- f
- r
- o
- m
-  
- o
- t
- h
- e
- r
-  
- c
- l
- o
- n
- e
- s
- .

**Cons:**

- N
- e
- e
- d
- s
-  
- t
- h
- e
-  
- n
- e
- t
- w
- o
- r
- k
-  
- i
- n
- s
- i
- d
- e
-  
- a
-  
- h
- o
- o
- k
-  
- t
- i
- m
- e
- o
- u
- t
- .

**Why Rejected:**

Worktrees share the main repo's objects and the agent pushes before closing; arch-ai removed the fetch.

### Implementation

Source: design for atm-bd-orchestration #1029 (ab-lead, 2 Dec 2026, share/atm-bd/1029-shared-module-design.md), approved by arch-ai 2 Dec with changes (a) and (b). The task.close flow is shared but its records wait for Rand's lock; the Cache adapter moves from orchestration later. Inputs: abd-dwb, hxd-b39, abd-fht, abd-kof.
