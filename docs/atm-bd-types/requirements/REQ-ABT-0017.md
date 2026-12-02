# Requirement: Profile hook script mapping

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-11-30  
**Last Updated:** 2026-11-30  
**Owner:** Rand Lee  

---

## REQ-ABT-0017: Profile hook script mapping

**Status:** Draft  

### Requirement Statement

Definitions: A profile is the deserialized Profile structure for a profile.toml manifest. A hook is one of task.assign, task.start, and task.close. A hook script path is the string value associated with a hook in the manifest's hooks table.

**MUST statements:**

- A profile MUST represent each hook entry as a mapping from one hook to one hook script path.

### Rationale

The profile manifest identifies the script associated with each registered task hook.

### Success Criteria

**Acceptance Criteria:**

- [ ] A profile hooks table with one string value for each supplied hook deserializes into one path per supplied hook.
- [ ] A profile hooks table containing a list in place of a hook script path fails deserialization.

### Implementation Notes

Current 0.4.0 behavior: the hooks map may omit hooks; it does not enforce that a script exists. Source: crates/atm-bd-types/src/plugin.rs:14-22 and crates/atm-bd-types/src/hook.rs:147-155.
