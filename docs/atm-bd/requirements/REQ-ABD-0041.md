# Requirement: The queues command is the phase's status report, with the verify check's errors first

**Status:** Draft  
**Version:** 0.2.0  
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
- The `must_fix` list MUST hold one entry for each error that the phase check reports.
- Each `must_fix` entry MUST name its typed error.
- Each `must_fix` entry MUST state the remedy for its error.
- When the phase file cannot be loaded, the `must_fix` list MUST hold that error.
- When the phase file names a profile that is not installed, the `must_fix` list MUST hold that error.
- When the `must_fix` list is not empty, the `report` value MUST say that the report is INCOMPLETE because beads may be missing from the queues and from cron.
- When the `must_fix` list is not empty, the `report` value MUST tell the phase-lead to fix the errors now.
- The JSON object MUST hold an `idle_agents` list of the team members who have no assigned or active atm task.
- Each `must_fix` entry MUST also be printed to stderr.
- The help text of `atm-bd queues` MUST describe the command as a status report for the phase-lead, the user or an oversight agent.
- `atm-bd queues --phase <x>` MUST exit 0 when the `must_fix` list is not empty.

**MUST NOT statements:**

- The core MUST NOT hold a second copy of the phase check for `atm-bd queues`.

### Rationale

Rand Lee: the phase check must be "called by atm-bd queues (and any errors reported)". The phase-lead, the user or an oversight agent reads the queues to see what is waiting and who is free. When the check fails, handwritten beads may not be picked up by the queues or by cron, so the report is incomplete; each error is a call to action for the phase-lead, whose fundamental responsibility is to fix it at once. The errors come first so that no reader takes the lists for the whole picture. The command still exits 0 and prints the lists, so a broken phase can be read and repaired.

### Success Criteria

**Acceptance Criteria:**

- [ ] With a test profile whose `validate` method returns a blocking finding `blocked-1` and a non-blocking finding `info`, `atm-bd queues --phase <x>` exits 0 and prints a JSON object whose first two keys are `must_fix` and `report`.
- [ ] In that run, `must_fix` is `PLUGIN_FINDINGS: finding=blocked-1, blocking=true. Resolve the plug-in findings, then retry start.`, `PLUGIN_FINDINGS: finding=info, blocking=false. Resolve the plug-in findings, then retry start.` and `PLUGIN_FINDINGS: Resolve the plug-in findings, then retry start.`
- [ ] In that run, `report` starts with `INCOMPLETE: ` and tells the phase-lead to fix the errors now.
- [ ] In that run, stderr holds each `must_fix` entry, then the `report` text.
- [ ] With a phase file that names a profile that is not installed, `atm-bd queues --phase <x>` exits 0, and `must_fix` holds one entry that names the profile and `atm-bd install <profile>`.
- [ ] With a test profile whose checks pass, `must_fix` is an empty list and `report` is `complete`.
- [ ] With team members alice, bob, carol and dave, and tasks of alice (assigned), bob (active) and carol (complete), `idle_agents` is `["carol", "dave"]`.
- [ ] `atm-bd queues -h` prints a description that names the phase-lead, the user and an oversight agent, `must_fix`, `ready` and `idle_agents`.
- [ ] `cli.py` has one function for the phase check, called by `verify`, `start` and `queues`.

### Dependencies

**Related:**

- REQ-ABD-0039
- REQ-ABD-0036

### Implementation Notes

Source: Rand Lee, 7 Dec 2026, verbatim: "atm-bd validate --phase x is required to be called in /atm-bd-planning and /hexide-bd-planning before merge of plan or plan update to develop. it should also be called by atm-bd queues (and any errors reported)". Rand Lee, 7 Dec 2026: "if it is already called verify, verify is fine." Rand Lee, 8 Dec 2026 (via ab-lead): queues is a status report for the phase-lead, the user or an oversight agent that shows agents with no task assigned and bd-ready beads not dispatched; each validation error is a call to action, the typed error plus the exact remedy; verify failing cannot be ignored, so the errors come first, marked must-fix; when verify fails, handwritten beads may not be picked up by queues or cron, so queues says the report is INCOMPLETE and tells the phase-lead to fix the errors now, the phase-lead's fundamental responsibility. Bead abd-1ua.96.

The phase check is the `_preflight` function in `cli.py`: phase lead, installed version, the bead list, then the profile's `validate`; `atm-bd queues` runs it without `--override`. It reads with `atm members` and `bd list`; `atm-bd queues` also reads `atm task list` for `idle_agents`. None of these changes state. A profile's `Finding` carries only an id and a blocking flag, so its entry uses the generic `PLUGIN_FINDINGS` remedy; a per-finding remedy needs a field on `Finding` (ab-lead is asking Rand). The core checks' remedies are the `Hook.START` rows of the fix table, so they name `atm-bd start`.

### Related Documents

**Requirements:**

- REQ-ABD-0039
- REQ-ABD-0036
