# Requirement: atm-bd instructions prints the startup identity lines

**Status:** Draft  
**Version:** 0.5.0  
**Created:** 2026-12-09  
**Last Updated:** 2026-12-09  
**Owner:** Rand Lee  

---

## REQ-ABD-0043: atm-bd instructions prints the startup identity lines

**Status:** Draft  

### Requirement Statement

`atm-bd instructions --harness <harness>` prints the session id, the ATM team and the identity, and reports an identity with no roster role on stderr.

**MUST statements:**

- `atm-bd instructions --harness <harness>` MUST print the session id read from the hook JSON on stdin, the ATM team and the identity.
- For an identity that has no roster role, it MUST print exactly one line on stderr and no role line.

### Rationale

An agent starting a session needs to know which session, team and identity it runs as. An identity missing from the roster gets no role line, and the one stderr line tells the operator why instead of the failure being swallowed. Rand's global session-start scripts will later make one call to `atm-bd instructions --harness <harness>`.

### Success Criteria

**Acceptance Criteria:**

- [ ] With `ATM_IDENTITY` set to an identity missing from the roster, `atm-bd instructions --harness claude` prints exactly one line on stderr, and no line on stdout starts with `Read .claude/agents/`.
- [ ] For the same roster identity and hook JSON, `atm-bd instructions --harness claude` and `atm-bd instructions --harness codex` print the same session id, ATM team and identity.
- [ ] With `{"session_id": "s-0043"}` on stdin, `atm-bd instructions --harness claude` prints the session id `s-0043`.

### Implementation Notes

Source: atm-bd role startup, final design v3, goal a) and R5, arch-ai for Rand Lee, 9 Dec 2026 (`~/.config/atm/share/sc-ai/atm-bd-startup-design-v3.md`); the session id comes from the hook JSON on stdin per msg 01M9DDA18TGKGBS0EJCFAVDYD3. Version 0.3.0 of this record was cut to REQ-ABD-0043 to REQ-ABD-0046 per msg 01M9DFSTR180KJW24B62ET0T2F. Sibling records REQ-ABD-0044 to REQ-ABD-0046 are not listed under Related until they exist in the repository.