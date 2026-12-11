# Requirement: The inbox check is one shared call that reads the inbox counts from one atm list

**Status:** Deprecated  
**Version:** 0.1.0  
**Created:** 2026-12-05  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABD-0037: The inbox check is one shared call that reads the inbox counts from one atm list

**Status:** Deprecated  

Deprecated 2026-12-10 by Rand Lee's ruling (relayed by arch-ai): records describe the one implementation that compiles; each profile owns its close hook and atm-bd ships no shared close hook, so atm_bd.inbox_clear is deleted. The statements below are kept for history.

### Requirement Statement

**MUST statements:**

- The atm-bd wheel MUST provide the function `atm_bd.inbox_clear(agent, team)`.
- The dev/fix close handler MUST make its inbox check by calling `atm_bd.inbox_clear`.
- A call of `atm_bd.inbox_clear(agent, team)` MUST run nothing but one `atm list <agent>@<team> --json --limit 1`.
- `atm_bd.inbox_clear` MUST return the pair (`bucket_counts.unread`, `bucket_counts.pending_ack`) read from the JSON output of that command.
- On a failed inbox read, `atm_bd.inbox_clear` MUST return a `CACHE_UNAVAILABLE` refusal in place of a pair of counts.

### Rationale

Every hook that asks whether an agent's inbox is clear gets the same answer from the same code, so the check lives once in the atm-bd wheel. One `atm list` limited to one row keeps the read inside the hook's time cap, and its `bucket_counts` object counts the whole inbox, while the listed rows and `count` cover only the rows returned. A read that failed says nothing about the inbox, so it is refused for retry (REQ-ABD-0005) and never reported as a clear inbox.

### Success Criteria

**Acceptance Criteria:**

- [ ] `from atm_bd import inbox_clear` succeeds against the installed atm-bd wheel.
- [ ] With `atm_bd.inbox_clear` replaced by a recorder, a completed close with a closed bead and valid evidence makes the dev/fix close handler call the recorder once with the closing agent and the phase's team.
- [ ] With the command replaced by a recorder that exits 0 and prints `{"count":1,"rows":[{}],"bucket_counts":{"unread":3,"pending_ack":2,"history":9}}`, `atm_bd.inbox_clear("dev", "team-a")` returns (3, 2).
- [ ] In the same run the recorder shows exactly one command, `atm list dev@team-a --json --limit 1`.
- [ ] With the command exiting 1, `atm_bd.inbox_clear("dev", "team-a")` returns a refusal whose error id is `CACHE_UNAVAILABLE`, and no pair.
- [ ] With the command timing out, the call returns the same refusal.
- [ ] With the command exiting 0 and printing `{"count":0,"rows":[]}`, the call returns the same refusal and not (0, 0).

### Dependencies

**Related:**

- REQ-ABD-0014
- REQ-ABD-0005

### Implementation Notes

Source: Rand Lee, 5 Dec 2026, direct to hex-lead (relayed in ATM message 01M94FKFF8ZJ55PRJ22WFV954P): "this should be a shared call as well. shared call that is in atm-bd wheel". Bead abd-1ua.68. The dev/fix close handler's inbox check is the one REQ-ABD-0014 requires. REQ-ABD-0005's recorded ruling applies to the failed read: the inbox read is refused with CACHE_UNAVAILABLE naming the read.

Diagram edges covered (ADR-ABD-0003, by decision and label): inbox "read fails"; inbox "unread"; inbox "pending ack"; inbox "clear".

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0003