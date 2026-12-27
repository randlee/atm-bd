# Decision: atm-bd queues is built from parallel collectors

**Status:** Approved  
**Version:** 1.2.2  
**Created:** 2026-12-17  
**Last Updated:** 2026-12-22  
**Owner:** Rand Lee  
**Decision Date:** 2026-12-17  

---

## ADR-ABD-0011: atm-bd queues is built from parallel collectors

**Status:** Approved  

### Related Documents

**Requirements:**

- REQ-ABD-0090
- REQ-ABD-0091
- REQ-ABD-0039
- REQ-ABD-0041
- REQ-ABD-0036
- REQ-ABD-0092
- REQ-ABD-0093
- REQ-ABD-0094
- REQ-ABD-0095
- REQ-ABD-0096
- REQ-ABD-0097
- REQ-ABD-0098
- REQ-ABD-0099
- REQ-ABD-0100
- REQ-ABL-0044

**External References:**

- [issue #609](https://github.com/randlee/atm-bd/issues/609) a `bd` timeout produced no queues report
- [phase m requirements](../../plans/phase-m/requirements.md) the requirements that replace the copy
- [atm-bd-orchestration queues.py at 9ab8be433](https://github.com/randlee/atm-bd-orchestration/blob/9ab8be433/apps/atm-bd-console/src/atm_bd_console/queues.py) baseline command; its `queues` parser is cli.py lines 68-77

### Context

atm-bd-orchestration already has a working `atm-bd queues` command: a read-only phase queue report with a fixed queue table, labels and actors, and an established parser. The atm-bd `queues` command was expected to use that command as its baseline, but the atm-bd version diverged from it, including its own JSON keys (`ready`, `assigned`, `in_flight`, `blocked`, `next_actions`, `must_fix`, `report`, `running`, `warnings`, `idle_agents`) required by REQ-ABD-0039 and REQ-ABD-0041.

Forces: operators and agents already read the baseline's queues and labels, so a second, different report splits their meaning; unauthorized redesign costs review time and drifts from working code; and atm-bd-lite has no sanity stage, so the baseline's sanity queues can never be populated and would show dead schema.

Rand Lee, 17 Dec 2026, verbatim: "look at atm-bd-orchestration version of this method that was expected to be baseline. copy to develop"; "I did not authorize ANY changes other than schema that is not relavent to atm-bd-lite"; "remove the sanity info"; "this is close to what I expect".

Revision 1.1.0, Rand Lee, 19 Dec 2026, verbatim: "queues is atm-bd default impelementation of 'atm-bd queues' subcommand which other profiles can override. just like 'atm-bd console'".

Revision 1.2.0, phase m (Rand Lee, issue #609 and `docs/plans/phase-m/requirements.md`): the copied command runs its `bd` reads one after another with no overall time limit. In #609 a `bd` read timed out and `atm-bd queues` produced no report at all, so cron and operators saw nothing for the phase.

Forces for revision 1.2.0: a slow or failing source (`bd`, ATM, git, GitHub or the host) must not stop the whole report; the caller needs an answer within its own deadline; and readiness must be calculated in one place, not in each command that needs it.

### Decision

Revision 1.2.0 replaces the 1.1.0 decision below. `atm-bd queues` is built from collectors in `python/atm_bd/collectors/` (`bd`, `atm`, `git`, `github` and `host`) that run in parallel, the bead cache, a deadline set by the caller, and one readiness calculation (REQ-ABD-0092 to REQ-ABD-0100). The copied orchestration command in `python/atm_bd/orchestration/` is deleted. The report remains the core default of the profile `queues` method, `CoreProfile.queues(ctx) -> int`, which a profile may override as it may override `console` (REQ-ABD-0036).

Superseded decision, revision 1.1.0, kept as history:

`atm-bd queues` IS the atm-bd-orchestration `queues` command at commit `9ab8be433`, copied into the atm-bd package `atm_bd/orchestration/`: its `queues.py` and its `queues` parser (`--phase` or `--root`, `--all`, `--stack`, `--json`, `--min-age`, `--state-file`).

The copied command is the core default of the profile `queues` method, `CoreProfile.queues(ctx) -> int`. A profile may override `queues` as it may override `console` (REQ-ABD-0036).

Exactly three divergences are permitted, each schema irrelevant to atm-bd-lite and each authorized by Rand Lee:

1. The sanity schema is removed, because atm-bd-lite has no sanity stage.
2. The phase file key: the copy reads the core phase file's `phase-lead` key, not the orchestration phase file's `lead` key.
3. The phase file reading: the copy's `phase_file` drops the orchestration `templates` and `plan` rows.

For divergence 1, exactly this is removed:

- the `needs_sanity` queue row ("Dev complete -> needs sanity dispatch", actor `lead -> dev-sanity`) and the code that fills it (the `SANITY` / `stage:dev-sanity` branch);
- the `needs_dev_fix` queue row ("Sanity FAIL -> needs dev-fix dispatch", actor `lead -> dev`) and the code that fills it (the `sanity_child` test and its "handled by dev-fix" not-ready row);
- the `SANITY` stage label constant;
- the `sanity_finding` metadata check;
- the `sane` not-ready kind (the `dev-sanity` and `sanity` entries of `NOT_READY_KINDS` and `sane` in the not-ready summary);
- the sanity wording in `needs_qa`: its label becomes "Dev complete -> needs QA dispatch" in place of "Sanity PASS -> needs QA dispatch", and its row detail no longer says "quick fix (no sanity)" or "sanity passed".

Every other queue row, label and actor is kept verbatim. Any other change to the copied module is out of scope.

### Rationale

Revision 1.2.0: a report built from parallel collectors with a caller deadline still answers when one source is slow or fails, which the copied command did not do in #609; one readiness calculation removes the separate ready logic each copy carried. History (1.1.0): The baseline is working code that its users already read; copying it is cheaper and safer than redesigning it, and it was the expected baseline. Removing the sanity schema keeps every queue that atm-bd-lite can populate while dropping rows and labels that would always be empty or misleading there. The `phase-lead` key and the dropped `templates` and `plan` rows follow the core phase file that atm-bd-lite reads.

### Consequences

**Positive:**

- (1.2.0) A `bd` timeout no longer produces an empty result: the report is built from the collectors that finished within the caller's deadline.
- (1.2.0) Readiness is calculated in one place, `python/atm_bd/ready.py` (REQ-ABD-0092).
- One queue vocabulary (keys, labels and actors) across atm-bd-orchestration and atm-bd; a reader of one report can read the other.
- The scope of the port is checkable: a diff against the baseline at `9ab8be433` shows only the three divergences listed above.

**Negative:**

- (1.2.0) The report is no longer comparable line by line with the orchestration baseline at `9ab8be433`; that diff check no longer applies.
- (1.2.0) A report built before the deadline may be partial; readers must check which collectors did not finish.
- (1.2.0) atm-bd carries and maintains its own collectors, bead cache and readiness code instead of copied code.
- (1.2.1) Queues and cron may disagree on which beads are ready: `atm-bd queues` reports `bd ready`'s beads when `bd ready` answers, while the lite cron never runs `bd ready` and takes `ready_ids` of the rows its tick read (REQ-ABL-0044), which treats a blocker outside the phase as blocking unless bd ready has cleared it (REQ-ABD-0101). Amended 1.2.2 for Rand Lee's rulings of 22 Dec 2026: "proceed w/ tracking outside blockers" and "anchors are not used to block. anchors are info".
- It supersedes the parts of REQ-ABD-0039 and REQ-ABD-0041 that the copied command cannot meet: the old JSON keys `ready`, `assigned`, `in_flight`, `blocked`, `next_actions`, `must_fix`, `report`, `running`, `warnings` and `idle_agents` (REQ-ABD-0041 statements 2-18); running the `atm-bd verify` phase check (REQ-ABD-0041 statement 1); and the profile `queues` method lists and commands (REQ-ABD-0039 statements 2 and 3). REQ-ABD-0039 statement 1 (cron) stays. Consumers of the old keys must move to the baseline schema (REQ-ABD-0090); the phase file decides the ATM team and identity (REQ-ABD-0091).
- atm-bd carries a second copy of the command; a fix in the baseline must be copied over by hand.
- A profile that later adds a sanity stage must restore the removed rows through a new decision.

### Alternatives Considered

#### Alternative 1: Keep the atm-bd queues report and its JSON keys

**Description:**

Keep the existing atm-bd design required by REQ-ABD-0039 and REQ-ABD-0041.

**Pros:**

- No change for current readers of the old keys.

**Cons:**

- Two different queue reports for the same phases.

**Why Rejected:**

Rand Lee directed that the orchestration version is the baseline and authorized no other changes.

#### Alternative 2: Copy the baseline unchanged, sanity rows included

**Description:**

Copy the command byte for byte.

**Pros:**

- Zero divergence.

**Cons:**

- Shows sanity queues and labels that atm-bd-lite can never fill.

**Why Rejected:**

atm-bd-lite has no sanity stage; Rand Lee: "remove the sanity info".

#### Alternative 3: Copy the baseline and improve it while porting

**Description:**

Rework labels, rows or options during the copy.

**Pros:**

- Chance to tidy the report.

**Cons:**

- Unreviewed drift from working code.

**Why Rejected:**

Rand Lee: "I did not authorize ANY changes other than schema that is not relavent to atm-bd-lite".

#### Alternative 4: Keep the copied orchestration command (revision 1.1.0)

**Description:**

Keep `atm-bd queues` as the copy in `python/atm_bd/orchestration/` with its three divergences.

**Pros:**

- Same code and vocabulary as atm-bd-orchestration; the scope stays checkable by diff.

**Cons:**

- Its sequential `bd` reads have no overall deadline; one failing read stops the whole report.

**Why Rejected:**

In #609 a `bd` timeout produced no report; phase m (Rand Lee) replaced the copy with parallel collectors, the bead cache, a caller deadline and one readiness calculation.
