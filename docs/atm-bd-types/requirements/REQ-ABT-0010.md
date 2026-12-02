# Requirement: Hook reply serialization

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-11-30  
**Last Updated:** 2026-11-30  
**Owner:** Rand Lee  

---

## REQ-ABT-0010: Hook reply serialization

**Status:** Draft  

### Requirement Statement

Definitions: `HookReply::to_json` is the method that serializes a `HookReply` to a JSON string. A conforming hook reply is a JSON object with result `not-applicable`, `pass-through`, `refused` or `handled`. A refused reply contains `message`. A handled reply contains `atm-action`, an array of 1 through 32 actions. An attempted handled reply with any other action count is serialized as a refused reply with REQUEST_INVALID.

**MUST statements:**

- HookReply::to_json MUST serialize its input as a conforming hook reply.

### Rationale

The receiving ATM hook interface expects one supported reply object and limits the number of actions.

### Success Criteria

**Acceptance Criteria:**

- [ ] Serialization produces the declared result for each reply variant, including refusal for handled action counts outside 1 through 32.

### Implementation Notes

Current crate behavior is described by crates/atm-bd-types/src/wire.rs.
