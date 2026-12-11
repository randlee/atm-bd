# Requirement: The close hook answers refused instead of crashing

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-10  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABL-0034: The close hook answers refused instead of crashing

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- When an exception is raised while the close hook handles a task close, the close hook MUST answer refused with CACHE_UNAVAILABLE.
- When the stdin of the close hook does not parse as a HookRequest, the close hook MUST answer refused with the refusal that the HookRequest parse returns.

### Rationale

A hook that crashes writes no reply, so ATM cannot tell the closing agent what failed. Turning every failure into a refused answer keeps one reply shape and one error format.

### Success Criteria

**Acceptance Criteria:**

- [ ] With a bd runner that raises, the close hook's stdout holds one refused HookReply whose error is CACHE_UNAVAILABLE.
- [ ] With a stdin that is not a valid HookRequest, the close hook's stdout holds one refused HookReply carrying the parse refusal.

### Dependencies

**Related:**

- REQ-ABL-0006
- REQ-ABL-0033
- REQ-ABD-0007

### Implementation Notes

Source: Rand Lee's ruling of 10 Dec 2026, relayed by arch-ai: records describe the one implementation that compiles; the close-hook rules of the deprecated shared records are rehomed only where lite's own task.close hook implements them. Rehomed from REQ-ABD-0007. Implemented at plugins/atm-bd-lite/scripts/atm-bd-task-hook-impl.py:123-134 (parse refusal 126-128; exception to CACHE_UNAVAILABLE 130-131; refusal to refused reply 132-133), launched by plugins/atm-bd-lite/scripts/atm-bd-task-hook.py:6-8.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0003