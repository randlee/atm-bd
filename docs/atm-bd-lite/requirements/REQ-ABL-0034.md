# Requirement: The close hook answers refused instead of crashing

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-10  
**Last Updated:** 2026-12-18  
**Owner:** Rand Lee  

---

## REQ-ABL-0034: The close hook answers refused instead of crashing

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- When an exception is raised while the close hook handles a task close, the close hook MUST answer refused with the message "hook failed: <error>; retry".
- When the stdin of the close hook does not parse as a HookRequest, the close hook MUST answer refused with the refusal that the HookRequest parse returns.

### Rationale

A hook that crashes writes no reply, so ATM cannot tell the closing agent what failed. Turning every failure into a refused answer keeps one reply shape and one error format.

### Success Criteria

**Acceptance Criteria:**

- [ ] With a bd runner that raises, the close hook's stdout holds one refused HookReply whose message is "hook failed: <error>; retry".
- [ ] With a stdin that is not a valid HookRequest, the close hook's stdout holds one refused HookReply carrying the parse refusal.

### Dependencies

**Related:**

- REQ-ABL-0006
- REQ-ABL-0033
- REQ-ABD-0007

### Implementation Notes

Source: Rand Lee's ruling of 10 Dec 2026, relayed by arch-ai: records describe the one implementation that compiles; the close-hook rules of the deprecated shared records are rehomed only where lite's own task.close hook implements them. Rehomed from REQ-ABD-0007. Amendment 2026-12-18: Rand Lee's 2026-12-18 router ruling (fix bead abd-phase-d.8.d8-r5-fix; ADR-ABD-0010 version 1.1.0) moves both replies to the router entry crates/atm-bd-types/python/atm_bd/route_hook.py: the HookRequest parse refusal is returned as the refused reply, and an exception becomes the refused reply "hook failed: <error>; retry".

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0003