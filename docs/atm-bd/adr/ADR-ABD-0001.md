# Decision: atm-bd start and stop: commands, phase config and split of work

**Status:** Approved  
**Version:** 0.1.6  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-19  
**Owner:** Rand Lee  
**Decision Date:** 2026-12-02  

---

## ADR-ABD-0001: atm-bd start and stop: commands, phase config and split of work

**Status:** Approved  

> **Amended (19 Dec 2026):** the PhaseProfile Protocol method list now matches REQ-ABD-0036 (hook_adapters, install, upgrade, start, stop, cancel, validate, cron, queues, console, session_context); the count "eight" is dropped.

### Related Documents

**Requirements:**

- REQ-ABT-0023
- REQ-ABT-0024
- REQ-ABD-0001
- REQ-ABD-0002
- REQ-ABD-0003
- REQ-ABD-0004
- REQ-ABL-0018
- REQ-ABL-0019

### Context

A phase is worked by a team under one plugin (atm-bd-lite or an extension), and its hooks and cron must be registered for that team: ATM keys hook registrations by (team, phase, hook) (ADR-068 D5), so there is no global hook. Starting and stopping a phase therefore needs one command that every plugin shares.

**Background:**

Forces: every plugin needs the same phase, team, phase-lead and plugin fields, but each plugin also has fields of its own. The beads of a phase and the git work can live in different repos: atm-dev's beads live in atm-core while its git work happens in atm-bd-orchestration. The shared crate atm-bd-types reaches Python through the wheel and must stay pure; the bd, git and atm calls need a shell. A failed start must leave nothing half-registered.

**Problem Statement:**

How does a team start and stop a phase, which fields of the phase config does atm-bd own, and where does each part of the work run?

### Decision

atm-bd provides `atm-bd start --phase <x>` and `atm-bd stop --phase <x>`, reading `.atm-bd/phase-<x>.toml`.

**Key Principles:**

- start parses and validates the phase config, runs beads validation and the plugin's validate, and exits non-zero with the standard error, changing nothing, if any of them fails; it then runs the plugin's start, then registers the profile's hook scripts and starts its cron (REQ-ABL-0018).
- stop disables the hook scripts that start registered, ends the cron (REQ-ABL-0019), then calls the plugin's stop only if the plugin config can be loaded. When phase and team can be read, stop still deregisters the phase if another shared field is invalid; if that invalid field prevents loading plugin config, it skips the plugin's stop (REQ-ABD-0002). Legacy phase files without `phase-lead` remain readable by stop and hooks; start still requires it (REQ-ABT-0023). Restart is start after stop; both are safe to run twice; there is no pause command.
- Shared fields (phase, team, `phase-lead` required for start, plugin, optional external_repo, optional integration_branch) are atm-bd's: atm-bd validates them and plugins do not. Start requires a non-empty `phase-lead` and checks that agent is on the configured team roster, reporting a typed diagnostic with a remedy if absent, without requiring any particular agent_type. A roster miss is a non-blocking warning; start continues. Legacy stop and hook parsing tolerate a missing `phase-lead` so existing phases can be stopped and hooks do not block. The `[plugin]` table is the plugin's: atm-bd passes it to the plugin as a dict without interpreting it.
- Rust (atm-bd-types, through the wheel) holds pure functions only: parsing and validating the shared fields into a typed PhaseConfig plus the plugin dict, and the standard error (ErrorId, message, remedy) from the existing table.
- The shared Python module (atm-bd-orchestration #1029) holds the atm-bd CLI, the bd, git and atm calls, and hook and cron registration for the team.
- Each plugin package implements the PhaseProfile Protocol, whose methods are hook_adapters, install, upgrade, start, stop, cancel, validate, cron, queues, console and session_context (REQ-ABD-0036). ctx holds the phase config, the plugin dict, the team, the beads repo path and the main repo path.
- The main repo is external_repo if set, otherwise this repo; atm-bd uses its primary checkout and never checks which branch that checkout is on.

### Rationale

Validating shared fields once in atm-bd keeps every plugin from repeating it and gives one error format. Keeping the Rust side pure lets it be tested without a shell and shared through the wheel. Running every check before any change means a failed start needs no cleanup. Registering after the plugin's start, and deregistering before its stop, means hooks and cron fire only while the plugin's state exists.

### Consequences

**Positive:**

- Plugins get validated shared fields and a resolved main repo in ctx, so a plugin is only its own fields and the methods it overrides.
- A failed start changes nothing, so it is simply run again after the fix.
- Restart needs no command of its own: start after stop, each safe to repeat.
- Beads and git work can live in different repos through one shared field.

**Negative:**

- The work is split across three places (atm-bd-types, the shared Python module, each plugin), so a new shared field changes Rust, the wheel and the Python CLI together.
- With no branch check, a primary checkout left on the wrong branch is not caught by start; the team must keep it on its main branch.
- There is no pause: suspending a phase means a full stop, and resuming re-runs every check of start.

### Alternatives Considered

#### Alternative 1: A pause command

**Description:**

Suspend a phase's hooks and cron without stopping the plugin.

**Pros:**

- F
- a
- s
- t
- e
- r
-  
- r
- e
- s
- u
- m
- e
- .

**Cons:**

- A
-  
- t
- h
- i
- r
- d
-  
- s
- t
- a
- t
- e
-  
- t
- o
-  
- k
- e
- e
- p
-  
- c
- o
- n
- s
- i
- s
- t
- e
- n
- t
- .

**Why Rejected:**

Restart is start after stop, and both are safe to run twice, so pause adds a state without adding a capability.

#### Alternative 2: external_repo as a [plugin] field

**Description:**

Let each plugin name its own main repo.

**Pros:**

- a
- t
- m
- -
- b
- d
-  
- s
- t
- a
- y
- s
-  
- u
- n
- a
- w
- a
- r
- e
-  
- o
- f
-  
- r
- e
- p
- o
- s
- .

**Cons:**

- E
- v
- e
- r
- y
-  
- p
- l
- u
- g
- i
- n
-  
- r
- e
- s
- o
- l
- v
- e
- s
-  
- t
- h
- e
-  
- m
- a
- i
- n
-  
- r
- e
- p
- o
-  
- i
- t
- s
- e
- l
- f
- .

**Why Rejected:**

The main repo is part of ctx for every plugin, so atm-bd must own and resolve it; it is a shared field.

#### Alternative 3: Plugins validate the shared fields

**Description:**

Each plugin checks phase, team, hooks and cron itself.

**Pros:**

- N
- o
-  
- s
- h
- a
- r
- e
- d
-  
- v
- a
- l
- i
- d
- a
- t
- o
- r
- .

**Cons:**

- T
- h
- e
-  
- s
- a
- m
- e
-  
- c
- h
- e
- c
- k
- s
-  
- a
- n
- d
-  
- e
- r
- r
- o
- r
-  
- t
- e
- x
- t
-  
- r
- e
- p
- e
- a
- t
- e
- d
-  
- i
- n
-  
- e
- v
- e
- r
- y
-  
- p
- l
- u
- g
- i
- n
- .

**Why Rejected:**

atm-bd validates the shared fields once, returning the standard error; plugins validate only their own fields.

#### Alternative 4: Shell calls in Rust

**Description:**

Let atm-bd-types run bd, git and atm.

**Pros:**

- O
- n
- e
-  
- l
- a
- n
- g
- u
- a
- g
- e
-  
- f
- o
- r
-  
- s
- t
- a
- r
- t
-  
- a
- n
- d
-  
- s
- t
- o
- p
- .

**Cons:**

- T
- h
- e
-  
- c
- r
- a
- t
- e
-  
- i
- s
-  
- n
- o
-  
- l
- o
- n
- g
- e
- r
-  
- p
- u
- r
- e
-  
- o
- r
-  
- t
- e
- s
- t
- a
- b
- l
- e
-  
- w
- i
- t
- h
- o
- u
- t
-  
- a
-  
- s
- h
- e
- l
- l
- .

**Why Rejected:**

atm-bd-types stays pure functions reached through the wheel; the shared Python module makes the calls.

#### Alternative 5: Check the main repo's branch

**Description:**

Refuse start when the primary checkout is not on an expected branch.

**Pros:**

- C
- a
- t
- c
- h
- e
- s
-  
- a
-  
- c
- h
- e
- c
- k
- o
- u
- t
-  
- o
- n
-  
- t
- h
- e
-  
- w
- r
- o
- n
- g
-  
- b
- r
- a
- n
- c
- h
- .

**Cons:**

- a
- t
- m
- -
- b
- d
-  
- w
- o
- u
- l
- d
-  
- h
- a
- v
- e
-  
- t
- o
-  
- k
- n
- o
- w
-  
- e
- a
- c
- h
-  
- t
- e
- a
- m
- '
- s
-  
- m
- a
- i
- n
-  
- b
- r
- a
- n
- c
- h
- .

**Why Rejected:**

The team picks its main branch (develop by practice, or an integration branch) and works in worktrees off it, so scripts never check the branch.

### Implementation

Version 0.1.5: abd-1ua.71: "no cron" was not Rand Lee's ruling (ab-lead, 5 Dec 2026); the phase cron follows Rand Lee's locked cron design (cron-design.html). Start registers the profile's three hook scripts and its cron; the phase file lists neither (REQ-ABL-0018). Rand Lee, 4 Dec 2026 23:23, relayed by arch-ab 23:25: "Every atm-bd profile requires phase-lead (not lead role)." Rand Lee 18:19: validate the named agent for roster membership, not agent_type. Out of scope: the rules for when external_repo applies (abd-fht). Beads: abd-kof (this design), abd-vjw (per-team registration, REQ-ABL-0018 and REQ-ABL-0019), abd-fht (cross-repo rules). atm-core ADR-068 D5 keys registrations by (team, phase, hook). integration_branch was added to the shared fields by Rand Lee's approval at 17:50 on 3 Dec 2026 (relayed by arch-ai; REQ-ABT-0023).
