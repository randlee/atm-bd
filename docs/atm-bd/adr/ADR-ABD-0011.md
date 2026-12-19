# Decision: atm-bd queues is the orchestration queues command, copied

**Status:** Approved  
**Version:** 1.1.0  
**Created:** 2026-12-17  
**Last Updated:** 2026-12-19  
**Owner:** Rand Lee  
**Decision Date:** 2026-12-17  

---

## ADR-ABD-0011: atm-bd queues is the orchestration queues command, copied

**Status:** Approved  

### Related Documents

**Requirements:**

- REQ-ABD-0090
- REQ-ABD-0091
- REQ-ABD-0039
- REQ-ABD-0041
- REQ-ABD-0036

**External References:**

- [atm-bd-orchestration queues.py at 9ab8be433](https://github.com/randlee/atm-bd-orchestration/blob/9ab8be433/apps/atm-bd-console/src/atm_bd_console/queues.py) baseline command; its `queues` parser is cli.py lines 68-77

### Context

atm-bd-orchestration already has a working `atm-bd queues` command: a read-only phase queue report with a fixed queue table, labels and actors, and an established parser. The atm-bd `queues` command was expected to use that command as its baseline, but the atm-bd version diverged from it, including its own JSON keys (`ready`, `assigned`, `in_flight`, `blocked`, `next_actions`, `must_fix`, `report`, `running`, `warnings`, `idle_agents`) required by REQ-ABD-0039 and REQ-ABD-0041.

Forces: operators and agents already read the baseline's queues and labels, so a second, different report splits their meaning; unauthorized redesign costs review time and drifts from working code; and atm-bd-lite has no sanity stage, so the baseline's sanity queues can never be populated and would show dead schema.

Rand Lee, 17 Dec 2026, verbatim: "look at atm-bd-orchestration version of this method that was expected to be baseline. copy to develop"; "I did not authorize ANY changes other than schema that is not relavent to atm-bd-lite"; "remove the sanity info"; "this is close to what I expect".

Revision 1.1.0, Rand Lee, 19 Dec 2026, verbatim: "queues is atm-bd default impelementation of 'atm-bd queues' subcommand which other profiles can override. just like 'atm-bd console'".

### Decision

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

The baseline is working code that its users already read; copying it is cheaper and safer than redesigning it, and it was the expected baseline. Removing the sanity schema keeps every queue that atm-bd-lite can populate while dropping rows and labels that would always be empty or misleading there. The `phase-lead` key and the dropped `templates` and `plan` rows follow the core phase file that atm-bd-lite reads.

### Consequences

**Positive:**

- One queue vocabulary (keys, labels and actors) across atm-bd-orchestration and atm-bd; a reader of one report can read the other.
- The scope of the port is checkable: a diff against the baseline at `9ab8be433` shows only the three divergences listed above.

**Negative:**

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