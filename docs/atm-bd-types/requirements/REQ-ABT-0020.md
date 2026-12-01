# Requirement: INBOX_NOT_CLEAR task-close refusal

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-01  
**Last Updated:** 2026-12-01  
**Owner:** Rand Lee  

---

## REQ-ABT-0020: INBOX_NOT_CLEAR task-close refusal

**Status:** Draft  

### Requirement Statement

Definitions: INBOX_NOT_CLEAR is an error identifier, as REQ-ABT-0006 defines that term. A Fix and the fix lookup are as defined in REQ-ABT-0006. The closing agent is the agent that requested the task close. An unread message is a message in the closing agent's inbox that the closing agent has not read. A pending ack is a message in the closing agent's inbox that awaits the closing agent's acknowledgement.

**MUST statements:**

- When the closing agent has an unread message or a pending ack, the task-close hook MUST refuse the task close with the error identifier INBOX_NOT_CLEAR.
- For hook task.close and error identifier INBOX_NOT_CLEAR, the fix lookup MUST return a Fix.

### Rationale

INBOX_NOT_CLEAR is a close-hook refusal any profile can give, so it lives in the shared crate beside the fix lookup.

### Success Criteria

**Acceptance Criteria:**

- [ ] Request a task close from an agent with one unread message and verify the answer is refused with error identifier INBOX_NOT_CLEAR.
- [ ] Request a task close from an agent with one pending ack and verify the answer is refused with error identifier INBOX_NOT_CLEAR.
- [ ] Call fix with task.close and INBOX_NOT_CLEAR and verify the result is a Fix.

### Dependencies

**Requires:**

- REQ-ABT-0006

### Implementation Notes

Named by the arch-ai step-3 ruling (ab-lead-step3-rulings.md, "The two ErrorIds", items 1 and 2): INBOX_NOT_CLEAR lives in the shared crate atm-bd-types. Not yet in crates/atm-bd-types/src/hook.rs ErrorId.