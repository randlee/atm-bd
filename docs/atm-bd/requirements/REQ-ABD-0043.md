# Requirement: atm-bd instructions prints the startup identity lines

**Status:** Draft  
**Version:** 0.6.0  
**Created:** 2026-12-09  
**Last Updated:** 2026-12-09  
**Owner:** Rand Lee  

---

## REQ-ABD-0043: atm-bd instructions prints the startup identity lines

**Status:** Draft  

### Requirement Statement

`atm-bd instructions --harness <harness>` prints one session line naming the session id, the ATM team and the identity, and reports an identity with no roster role on stderr.

**MUST statements:**

- `atm-bd instructions --harness <harness>` MUST print the line `session=<session id> team=<ATM team> identity=<identity>`.
- For an identity that has no roster role, `atm-bd instructions` MUST print exactly one line on stderr.

### Rationale

An agent starting a session needs to know which session, team and identity it runs as. An identity missing from the roster gets no role line, and the one stderr line tells the operator why instead of the failure being swallowed. Rand's global session-start scripts will later make one call to `atm-bd instructions --harness <harness>`.

### Success Criteria

**Acceptance Criteria:**

- [ ] With `ATM_IDENTITY` set to an identity missing from the roster, `atm-bd instructions --harness claude` prints exactly one line on stderr, and no line on stdout starts with `Read .`.
- [ ] With `ATM_IDENTITY=dev@atm-bd` in the roster and `{"session_id":"s-0043"}` on stdin, `atm-bd instructions --harness claude` prints the line `session=s-0043 team=atm-bd identity=dev@atm-bd`.
- [ ] For the same roster identity and hook JSON, `atm-bd instructions --harness claude` and `atm-bd instructions --harness codex` print the same `session=` line.
- [ ] For an identity missing from the roster, `atm-bd instructions --harness claude` exits 0.
- [ ] `atm-bd session-start --harness <harness>` keeps its existing session, team and identity lines.

### Dependencies

**Related:**

- REQ-ABD-0044
- REQ-ABD-0045
- REQ-ABD-0046

### Implementation Notes

Source: atm-bd role startup, final design v3, goal a) and R5, arch-ai for Rand Lee, 9 Dec 2026 (`~/.config/atm/share/sc-ai/atm-bd-startup-design-v3.md`); the session id comes from the hook JSON on stdin per msg 01M9DDA18TGKGBS0EJCFAVDYD3. Version 0.3.0 of this record was cut to REQ-ABD-0043 to REQ-ABD-0046 per msg 01M9DFSTR180KJW24B62ET0T2F. Version 0.6.0 takes the statement wording arch-ai approved in msg 01M9DH0H95M7B8MXW3BKF2YMWH, with statement 1 as approved in msg 01M9DJ7A37PCCF95APKCG9M6PK; the session id still comes from the hook JSON on stdin (see the session id definition).