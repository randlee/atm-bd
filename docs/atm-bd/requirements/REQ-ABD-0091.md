# Requirement: atm-bd queues takes its ATM team and identity from the phase file

**Status:** Approved  
**Version:** 1.0.0  
**Created:** 2026-12-17  
**Last Updated:** 2026-12-17  
**Owner:** Rand Lee  

---

## REQ-ABD-0091: atm-bd queues takes its ATM team and identity from the phase file

**Status:** Approved  

### Requirement Statement

**MUST statements:**

- Every `atm` command that `atm-bd queues --phase <x>` runs MUST use the ATM team and the phase lead that the phase file of phase `<x>` names as its `--team` and `--as` values.
- `atm-bd queues --phase <x>` MUST succeed when the `ATM_IDENTITY` and `ATM_TEAM` environment variables are unset.

### Rationale

The phase decides which ATM team and identity read the phase's tasks, as in the atm-bd-orchestration baseline that ADR-ABD-0011 copies (`queues.py` `build()` at commit `9ab8be433`): `config.phase_caller` gives the team and lead, and `atm task list` runs with `--team <team> --as <lead>` and the environment `ATM_IDENTITY=<lead>`, `ATM_TEAM=<team>`. The caller's `ATM_TEAM` and `ATM_IDENTITY` never decide it, so the report is the same whoever runs it.

Rand Lee, 17 Dec 2026, verbatim: "ATM_IDENTITY is NOT required for atm-bd queues".

This requirement supersedes the REQ-ABD-0041 statements that branch on `ATM_IDENTITY` (the phase-lead remedy and the notify remedy).

### Success Criteria

**Acceptance Criteria:**

- [ ] With `ATM_IDENTITY` and `ATM_TEAM` unset, run `atm-bd queues --phase <x>` and observe that it succeeds.
- [ ] With `ATM_IDENTITY` and `ATM_TEAM` set to values other than the phase file's team and phase lead, run `atm-bd queues --phase <x>` and observe that every `atm` command it runs uses the phase file's team and phase lead.
- [ ] Observe that the output of the two runs above is identical.

### Dependencies

**Related:**

- ADR-ABD-0011
- REQ-ABD-0041
- REQ-ABD-0090