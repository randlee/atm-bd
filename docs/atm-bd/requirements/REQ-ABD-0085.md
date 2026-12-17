# Requirement: Validation of hook message variables

**Status:** Proposed  
**Version:** 1.0.0  
**Created:** 2026-12-17  
**Last Updated:** 2026-12-17  
**Owner:** atm-bd  

---

## REQ-ABD-0085: Validation of hook message variables

**Status:** Proposed  

### Requirement Statement

**MUST statements:**

- The message variables for every typed template MUST include `phase`.
- If `self_certify` is present in message variables, it MUST contain `bead`, `bd_state`, `commit`, `pr`, `reason` and `at`, with `bd_state` equal to `closed` or `claimed` and `commit` a 40-hex commit.
- When `self_certify` is malformed, atm-bd MUST return a typed refusal.

### Rationale

The template carries the phase used to select a profile. Self-certification supplies evidence when a hook cannot read the bead.

### Success Criteria

**Acceptance Criteria:**

- [ ] A typed template without `phase` fails validation.
- [ ] A self-certification missing a required field or with an invalid state or commit fails validation.
- [ ] A malformed self-certification produces a typed refusal.
