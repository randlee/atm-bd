# Requirement: One producer of role startup lines

**Status:** Draft  
**Version:** 0.4.0  
**Created:** 2026-12-09  
**Last Updated:** 2026-12-09  
**Owner:** Rand Lee  

---

## REQ-ABD-0043: One producer of role startup lines

**Status:** Draft  

### Requirement Statement

`atm-bd session-start` and `atm-bd instructions` share one producer of role lines, `instructions.resolve()`.

**MUST statements:**

- `atm-bd session-start` MUST get its role lines from `instructions.resolve()`.
- `atm-bd instructions` MUST print the role lines that `instructions.resolve()` returns.

### Rationale

One producer, `instructions.resolve()`, keeps `atm-bd session-start` and `atm-bd instructions` from drifting apart; global session-start scripts will later make one call to `atm-bd instructions --harness <h>`.

### Success Criteria

**Acceptance Criteria:**

- [ ] For a roster `qa` identity with no active phase, `atm-bd session-start` and `atm-bd instructions --harness claude` both print exactly the role line `Read .claude/agents/quality-mgr.md for your directive`.
- [ ] With an `atm-bd-lite` phase `sample` active, both commands print the same role lines, including `atm-bd-lite active on phase sample; read <role file>`.
- [ ] A test that replaces `instructions.resolve()` with a stub returning the line `stub role line` sees `stub role line` in the output of both commands.

### Implementation Notes

Source: atm-bd role startup, final design v3, R1, arch-ai for Rand Lee, 9 Dec 2026 (`~/.config/atm/share/sc-ai/atm-bd-startup-design-v3.md`). Version 0.3.0 of this record (17 statements) was split into REQ-ABD-0043 to REQ-ABD-0049 per Rand's ruling (msg 01M9DFK3ZZCJFFE1E9WMSA366T): small records of one or two statements each. Hooks install is out of scope.

### Dependencies

**Related:**

- REQ-ABD-0044
- REQ-ABD-0045
- REQ-ABD-0046
- REQ-ABD-0047
- REQ-ABD-0048
- REQ-ABD-0049
