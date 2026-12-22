# Requirement: atm-bd queues always prints the known results

**Status:** Approved  
**Version:** 1.0.0  
**Created:** 2026-12-22  
**Last Updated:** 2026-12-22  
**Owner:** Rand Lee  

---

## REQ-ABD-0095: atm-bd queues always prints the known results

**Status:** Approved  

### Requirement Statement

**MUST statements:**

- When a queues source fails or times out, `atm-bd queues` MUST print the results the other queues sources returned, plus one line per failed queues source that names what failed and the command or action that fixes it.
- `atm-bd queues` MUST give one exit status that names its result: 0 if every queues source answered, else 3 if it printed a partial report, else 2.

### Rationale

Issue #609: "the 'atm-bd queues' is required to always return an actionable result. if bd timeout occurs, the known results must be shown and a reasonable message displayed." A hook or cron caller reads the exit status to tell a complete report from a partial one without parsing the text.

### Success Criteria

**Acceptance Criteria:**

- [ ] With bd timed out and atm answering, the output shows the atm results and one bd line with its fix, and the exit status is 3.
- [ ] With every source answering, the exit status is 0.
- [ ] With bd giving no rows and atm failing, the exit status is 2.

### Related Documents

docs/plans/phase-m/requirements.md rule 18