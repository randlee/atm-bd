# Requirement: Close hook returns its actions as a list of ATM commands

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-11-30  
**Last Updated:** 2026-11-30  
**Owner:** Rand Lee  

---

## REQ-ABL-0008: Close hook returns its actions as a list of ATM commands

**Status:** Draft  

### Requirement Statement

Definitions: An ATM command is one command of the ATM command line. The close hook's actions are what it does in response to a task close.

**MUST statements:**

- The close hook MUST return its actions as a list of ATM commands.

### Rationale

A list of ATM commands gives every profile hook and cron function one return form.

### Success Criteria

**Acceptance Criteria:**

- [ ] Closing a task through the close hook yields a return value that is a list whose every item is an ATM command.

### Dependencies

**Related:**

- REQ-ABL-0009

### Implementation Notes

Source: anchor ANC-001 (summary A2) in docs/plans/atm-bd-shared-tool/anchors.json, stated by Rand on 2026-11-30: "atm hook/cron functions return atm command[] with atm commands." Anchor id: ANC-001.
