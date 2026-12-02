# Requirement: Policy parameter value types

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-11-30  
**Last Updated:** 2026-11-30  
**Owner:** Rand Lee  

---

## REQ-ABT-0014: Policy parameter value types

**Status:** Draft  

### Requirement Statement

Definitions: A policy parameter value is a ParamValue stored in Params.values. ParamValue is a Rust enum whose Int variant holds an i64 and whose Text variant holds a String.

**MUST statements:**

- Each policy parameter value MUST be either ParamValue::Int(i64) or ParamValue::Text(String).

### Rationale

Policy parameters are represented by a typed value in the profile's params table.

### Success Criteria

**Acceptance Criteria:**

- [ ] Inspect ParamValue and confirm that its variants are Int(i64) and Text(String).

### Implementation Notes

The documented POLICY_BAD_PARAMS policy loader behavior is outside this crate; its implementation is not present here.
