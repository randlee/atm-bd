# Requirement: The queues command is the phase's status report, with the verify check's errors first

**Status:** Draft  
**Version:** 0.3.0  
**Created:** 2026-12-08  
**Last Updated:** 2026-12-08  
**Owner:** Rand Lee  

---

## REQ-ABD-0041: The queues command is the phase's status report, with the verify check's errors first

**Status:** Draft  

### Requirement Statement

`atm-bd queues --phase <x>` is a status report for the phase-lead, the user or an oversight agent. It shows the bd-ready beads that have not been dispatched and the team members with no task assigned.

**MUST statements:**

- `atm-bd queues --phase <x>` MUST run the same phase check that `atm-bd verify --phase <x>` runs.
- The first key of the JSON object that `atm-bd queues --phase <x>` prints MUST be `must_fix`.
- The `must_fix` list MUST hold one entry for each blocking finding of the phase check.
- When the phase check fails, the `must_fix` list MUST hold the check's failure line.
- The `warnings` list MUST hold one entry for each non-blocking finding of the phase check.
- Each `must_fix` entry MUST name its typed error.
- Each `must_fix` entry MUST state the remedy for its error.
- Each remedy MUST name the command that was run: `atm-bd verify`, `atm-bd start` or `atm-bd queues`.
- When `ATM_IDENTITY` equals the `phase_lead` field of `.atm-bd/phase-<x>.toml`, each remedy MUST end by telling the caller to fix the errors immediately.
- When `ATM_IDENTITY` does not equal that `phase_lead` field, each remedy MUST say that the phase-lead must be notified.
- In that case each remedy MUST end with the command `atm send <phase_lead>@<team> 'Run atm-bd <command> --phase <x> and fix issues immediately'`.
- When the phase file cannot be loaded, the `must_fix` list MUST hold that error.
- When the phase file names a profile that is not installed, the `must_fix` list MUST hold that error.
- When the `must_fix` list is not empty, the `report` value MUST say that the report is INCOMPLETE because beads may be missing from the queues and from cron.
- When the `must_fix` list is not empty, the `report` value MUST tell the phase-lead to fix the errors now.
- The JSON object MUST hold an `idle_agents` list of the team members who have no assigned or active atm task.
- When `idle_agents` cannot be computed, `idle_agents` MUST be null.
- When `idle_agents` cannot be computed, the `must_fix` list MUST hold that error.
- When `idle_agents` cannot be computed, the other lists MUST still be printed.
- The `running` value MUST be false when `atm hook list` has no active row for the phase's team and phase.
- The `running` value MUST be false when `atm cron list` has no active row for the phase's team and phase.
- The `running` key MUST follow the `must_fix` and `report` keys.
- When `running` is false, stderr MUST hold the `PHASE NOT RUNNING` line.
- The `PHASE NOT RUNNING` line MUST name every atm list that has no active row for the phase.
- Each `must_fix` entry MUST also be printed to stderr.
- The help text of `atm-bd queues` MUST describe the command as a status report for the phase-lead, the user or an oversight agent.
- `atm-bd queues --phase <x>` MUST exit 0 when the `must_fix` list is not empty.

**MUST NOT statements:**

- A non-blocking finding MUST NOT be in the `must_fix` list.
- The `atm send` command in a remedy MUST NOT hold a placeholder.
- The core MUST NOT hold a second copy of the phase check for `atm-bd queues`.

### Rationale

Rand Lee: the phase check must be "called by atm-bd queues (and any errors reported)". The phase-lead, the user or an oversight agent reads the queues to see what is waiting and who is free. When the check fails, handwritten beads may not be picked up by the queues or by cron, so the report is incomplete; each error is a call to action for the phase-lead, whose fundamental responsibility is to fix it at once. The errors come first so that no reader takes the lists for the whole picture. The command still exits 0 and prints the lists, so a broken phase can be read and repaired.

### Success Criteria

**Acceptance Criteria:**

- [ ] With a test profile whose `validate` method returns a blocking finding `blocked-1` and a non-blocking finding `info`, run as the phase-lead, `atm-bd queues --phase <x>` exits 0 and prints a JSON object whose first three keys are `must_fix`, `report` and `running`.
- [ ] In that run, `must_fix` is `PLUGIN_FINDINGS: finding=blocked-1, blocking=true. Resolve the plug-in findings, then retry atm-bd queues. You are the phase-lead: fix the errors immediately.` and `PLUGIN_FINDINGS: Resolve the plug-in findings, then retry atm-bd queues. You are the phase-lead: fix the errors immediately.`
- [ ] In that run, `warnings` is `PLUGIN_FINDINGS: finding=info, blocking=false. Resolve the plug-in findings, then retry atm-bd queues. You are the phase-lead: fix the errors immediately.`
- [ ] With only the non-blocking finding `info`, `must_fix` is an empty list and `report` is `complete`.
- [ ] With only the non-blocking finding `info`, phase `sample`, phase-lead `phase-lead`, team `test-team` and `ATM_IDENTITY=oversight`, the `warnings` entry ends with `The phase-lead must be notified: atm send phase-lead@test-team 'Run atm-bd queues --phase sample and fix issues immediately'`.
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

- REQ-ABD-0039
- REQ-ABD-0036

### Implementation Notes

Source: Rand Lee, 7 Dec 2026, verbatim: "atm-bd validate --phase x is required to be called in /atm-bd-planning and /hexide-bd-planning before merge of plan or plan update to develop. it should also be called by atm-bd queues (and any errors reported)". Rand Lee, 7 Dec 2026: "if it is already called verify, verify is fine." Rand Lee, 8 Dec 2026 (via ab-lead): queues is a status report for the phase-lead, the user or an oversight agent that shows agents with no task assigned and bd-ready beads not dispatched; each validation error is a call to action, the typed error plus the exact remedy; verify failing cannot be ignored, so the errors come first, marked must-fix; when verify fails, handwritten beads may not be picked up by queues or cron, so queues says the report is INCOMPLETE and tells the phase-lead to fix the errors now, the phase-lead's fundamental responsibility. Rand Lee, 8 Dec 2026 (via ab-lead): only errors go in must_fix; non-blocking findings go in a separate field and do not set INCOMPLETE; the retry step names the command actually run; the caller is the phase-lead when ATM_IDENTITY equals the phase-lead named in `.atm-bd/phase-<x>.toml`, "No other lookup"; the phase-lead is told to fix the errors immediately, anyone else that the phase-lead must be notified, with the exact command, "No placeholders"; when the phase is not running, queues still shows everything but says prominently that the phase is NOT running, near the top and on stderr. Bead abd-1ua.96.

The phase check is the `_preflight` function in `cli.py`: phase lead, installed version, the bead list, then the profile's `validate`; `atm-bd queues` runs it without `--override`. It reads with `atm members` and `bd list`; `atm-bd queues` also reads `atm task list` for `idle_agents`. None of these changes state. A profile's `Finding` carries only an id and a blocking flag, so its entry uses the generic `PLUGIN_FINDINGS` remedy; a per-finding remedy needs a field on `Finding` (ab-lead is asking Rand). The core checks' remedies are the `Hook.START` rows of the fix table; `atm-bd start` in them is replaced with the command that was run. `running` reflects the hook and cron registrations that `atm-bd start` makes and `atm-bd stop` ends; it is true when both lists have an active row, and it is read with `atm._rows`, the read that `_settled` uses, for `atm hook list` and `atm cron list`; when either fails, `running` is null and `must_fix` holds that error.

### Related Documents

**Requirements:**

- REQ-ABD-0039
- REQ-ABD-0036
