# Requirement: Invalid hook request refusal

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-11-30  
**Last Updated:** 2026-11-30  
**Owner:** Rand Lee  

---

## REQ-ABT-0011: Invalid hook request refusal

**Status:** Draft  

### Requirement Statement

Definitions: An invalid task-hook request is a task-hook request whose JSON cannot decode as an envelope, whose hook is neither `task.assign`, `task.start` nor `task.close`, or whose `task_id` is missing or null. A refusal is a typed value containing an error ID and named context values. `HookRequest::parse` is the function that parses a task-hook request from a string and returns either a `HookRequest` or a `Refusal`. `REQUEST_INVALID` is the error code for `ErrorId::RequestInvalid`.

**MUST statements:**

- When a task-hook request is invalid, `HookRequest::parse` MUST return a refusal with error ID `REQUEST_INVALID`.

### Rationale

A caller can identify a request that the task-hook wire cannot parse.

### Success Criteria

Every invalid task-hook request produces a refusal with error ID `REQUEST_INVALID` from `HookRequest::parse`.

### Implementation Notes

Current behavior in atm-bd-types 0.4.0. Source: crates/atm-bd-types/src/wire.rs:115-129.
