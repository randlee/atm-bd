# Requirement: The queues command is the phase's status report, with the verify check's errors first

**Status:** Superseded  
**Version:** 0.4.0  
**Created:** 2026-12-08  
**Last Updated:** 2026-12-22  
**Owner:** Rand Lee  

---

## REQ-ABD-0041: The queues command is the phase's status report, with the verify check's errors first

**Status:** Superseded  

> **Superseded (17 Dec 2026):** every statement of this record is superseded. ADR-ABD-0011 covers running the verify check and the `must_fix`, `warnings`, `report`, `running` and `idle_agents` keys; REQ-ABD-0090 covers the output; REQ-ABD-0091 covers the remedies chosen by `ATM_IDENTITY`. REQ-ABD-0095 (22 Dec 2026) covers source failures and the exit codes. `atm-bd queues` is the copied orchestration command.

### Requirement Statement

`atm-bd queues --phase <x>` is a status report for the phase-lead, the user or an oversight agent. It shows the bd-ready beads that have not been dispatched and the team members with no task assigned.

**MUST statements:**

- `atm-bd queues --phase <x>` MUST run the phase check that `atm-bd verify --phase <x>` runs.
- `must_fix` MUST be the first key of the JSON object that `atm-bd queues` prints.
- Each blocking finding of the phase check MUST be a `must_fix` entry.
- Each non-blocking finding of the phase check MUST be a `warnings` entry.
- A failure to load the phase file or its profile MUST be a `must_fix` entry.
- Each `must_fix` entry MUST start with its typed error.
- Each remedy MUST name the command that was run.
- When `ATM_IDENTITY` equals the phase file's `phase_lead`, each remedy MUST end with `You are the phase-lead: fix the errors immediately.`
- When `ATM_IDENTITY` differs from the phase file's `phase_lead`, each remedy MUST end with `The phase-lead must be notified: atm send <phase_lead>@<team> "Run atm-bd verify --phase <x> and fix issues immediately"`.
- When `must_fix` is not empty, `report` MUST start with `INCOMPLETE: `.
- `idle_agents` MUST list the team members with no assigned or active atm task.
- When `idle_agents` cannot be computed, `idle_agents` MUST be null.
- ~~When `idle_agents` cannot be computed, that error MUST be a `must_fix` entry.~~ Superseded by REQ-ABD-0095 (22 Dec 2026): a source failure prints a failure line with its fix.
- When `atm hook list` has no active row for the phase, `running` MUST be false.
- When `atm cron list` has no active row for the phase, `running` MUST be false.
- When `running` is false, stderr MUST hold a `PHASE NOT RUNNING` line.
- ~~`atm-bd queues --phase <x>` MUST exit 0 when `must_fix` is not empty.~~ Superseded by REQ-ABD-0095 (22 Dec 2026): exit 0 complete, 3 partial, 2 nothing usable.

**MUST NOT statements:**

- A non-blocking finding MUST NOT make `report` INCOMPLETE.

### Rationale

Rand Lee: the phase check must be "called by atm-bd queues (and any errors reported)". The phase-lead, the user or an oversight agent reads the queues to see what is waiting and who is free. When the check fails, handwritten beads may not be picked up by the queues or by cron, so the report is incomplete; each error is a call to action for the phase-lead, whose fundamental responsibility is to fix it at once. The errors come first so that no reader takes the lists for the whole picture. The command still exits 0 and prints the lists, so a broken phase can be read and repaired.

### Success Criteria

**Acceptance Criteria:**

- [ ] With a test profile whose `validate` method returns a blocking finding `blocked-1` and a non-blocking finding `info`, run as the phase-lead, `atm-bd queues --phase <x>` exits 0 and prints a JSON object whose first three keys are `must_fix`, `report` and `running`.
- [ ] In that run, `must_fix` is `PLUGIN_FINDINGS: finding=blocked-1, blocking=true. Resolve the plug-in findings, then retry atm-bd queues. You are the phase-lead: fix the errors immediately.` and `PLUGIN_FINDINGS: Resolve the plug-in findings, then retry atm-bd queues. You are the phase-lead: fix the errors immediately.`
- [ ] In that run, `warnings` is `PLUGIN_FINDINGS: finding=info, blocking=false. Resolve the plug-in findings, then retry atm-bd queues. You are the phase-lead: fix the errors immediately.`
- [ ] With only the non-blocking finding `info`, `must_fix` is an empty list and `report` is `complete`.
- [ ] With only the non-blocking finding `info`, phase `sample`, phase-lead `phase-lead`, team `test-team` and `ATM_IDENTITY=oversight`, the `warnings` entry ends with `The phase-lead must be notified: atm send phase-lead@test-team "Run atm-bd verify --phase sample and fix issues immediately"`.
- [ ] When `idle_agents` fails with an error, `idle_agents` is null, the other lists are printed, and `must_fix` holds that one error with its remedy.
- [ ] With an active hook row and an inactive cron row for team `test-team` and phase `sample`, `running` is false, the lists are printed, and stderr is `PHASE NOT RUNNING: phase sample has no active atm cron; run atm-bd start to run it.`
- [ ] In that run, `report` starts with `INCOMPLETE: ` and tells the phase-lead to fix the errors now.
- [ ] In that run, stderr holds each finding line, then the check's failure line, then the `report` text.
- [ ] With a phase file that names a profile that is not installed, `atm-bd queues --phase <x>` exits 0, and `must_fix` holds one entry that names the profile and `atm-bd install <profile>`.
- [ ] With a test profile whose checks pass, `must_fix` is an empty list and `report` is `complete`.
- [ ] With team members alice, bob, carol and dave, and tasks of alice (assigned), bob (active) and carol (complete), `idle_agents` is `["carol", "dave"]`.
- [ ] `atm-bd queues -h` prints a description that names the phase-lead, the user and an oversight agent, `must_fix`, `running`, `warnings`, `ready` and `idle_agents`.
- [ ] `cli.py` has one function for the phase check, called by `verify`, `start` and `queues`.

### Dependencies

**Related:**

- REQ-ABD-0095
- REQ-ABD-0039
- REQ-ABD-0036

### Implementation Notes

Source: Rand Lee, 7 Dec 2026, verbatim: "atm-bd validate --phase x is required to be called in /atm-bd-planning and /hexide-bd-planning before merge of plan or plan update to develop. it should also be called by atm-bd queues (and any errors reported)". Rand Lee, 7 Dec 2026: "if it is already called verify, verify is fine." Rand Lee, 8 Dec 2026 (via ab-lead): queues is a status report for the phase-lead, the user or an oversight agent that shows agents with no task assigned and bd-ready beads not dispatched; each validation error is a call to action, the typed error plus the exact remedy; verify failing cannot be ignored, so the errors come first, marked must-fix; when verify fails, handwritten beads may not be picked up by queues or cron, so queues says the report is INCOMPLETE and tells the phase-lead to fix the errors now, the phase-lead's fundamental responsibility. Rand Lee, 8 Dec 2026 (via ab-lead): only errors go in must_fix; non-blocking findings go in a separate field and do not set INCOMPLETE; the retry step names the command actually run; the caller is the phase-lead when ATM_IDENTITY equals the phase-lead named in `.atm-bd/phase-<x>.toml`, "No other lookup"; the phase-lead is told to fix the errors immediately, anyone else that the phase-lead must be notified, with the exact command, "No placeholders", in Rand's words: `atm send <phase-lead>@<team> "Run atm-bd verify --phase <x> and fix issues immediately"`, filled in from the phase file and the team; when the phase is not running, queues still shows everything but says prominently that the phase is NOT running, near the top and on stderr. Bead abd-1ua.96.

The phase check is the `_preflight` function in `cli.py`: phase lead, installed version, the bead list, then the profile's `validate`; `atm-bd queues` runs it without `--override`. It reads with `atm members` and `bd list`; `atm-bd queues` also reads `atm task list` for `idle_agents`. None of these changes state. A profile's `Finding` carries only an id and a blocking flag, so its entry uses the generic `PLUGIN_FINDINGS` remedy; a per-finding remedy needs a field on `Finding` (ab-lead is asking Rand). The core checks' remedies are the `Hook.START` rows of the fix table; `atm-bd start` in them is replaced with the command that was run. `running` reflects the hook and cron registrations that `atm-bd start` makes and `atm-bd stop` ends; it is true when both lists have an active row, and it is read with `atm._rows`, the read that `_settled` uses, for `atm hook list` and `atm cron list`; when either fails, `running` is null and `must_fix` holds that error.

### Related Documents

**Requirements:**

- REQ-ABD-0039
- REQ-ABD-0036
