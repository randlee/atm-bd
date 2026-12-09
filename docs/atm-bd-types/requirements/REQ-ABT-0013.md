# Requirement: Reject unknown profile fields

**Status:** Draft  
**Version:** 0.1.1  
**Created:** 2026-11-30  
**Last Updated:** 2026-12-09  
**Owner:** Rand Lee  

---

## REQ-ABT-0013: Reject unknown profile fields

**Status:** Draft  

### Requirement Statement

Definitions: A profile manifest is a TOML document deserialized as the Rust Profile type. An unknown field is a top-level TOML key that is not a field of Profile. Profile deserialization parses TOML into the Rust Profile type. Profile is the Rust structure containing name, stages, hooks, templates, policy, and cron fields. To reject a manifest is to return a deserialization error instead of a Profile value.

**MUST statements:**

- Profile deserialization MUST reject a profile manifest containing an unknown field.

### Rationale

Rejecting unrecognized profile keys exposes misspelled or unsupported configuration.

### Success Criteria

**Acceptance Criteria:**

- [ ] Deserializing a profile manifest with an unknown top-level key returns an error.

### Implementation Notes

The current Profile stores hook scripts in a map keyed by Hook. Its template names use the closed Template enum; redesign target: variable template sets / phase lifecycle. The startup field was removed per D1 of the locked atm-bd startup design v3 (arch-ai for Rand Lee, 9 Dec 2026), which deletes the unused Profile.startup field.
