# Requirement: Guarded bead updates

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-11-30  
**Last Updated:** 2026-11-30  
**Owner:** Rand Lee  

---

## REQ-ABT-0009: Guarded bead updates

**Status:** Draft  

### Requirement Statement

Definitions: A bead is a tracked work item. BeadStore is the hook port for bead reads and guarded writes. A BeadPatch is a guarded assign, start, reopen, or close operation. A guard is the bead identity, status, and assignee captured in a BeadPatch snapshot. BEAD_RACED is the refusal code for a changed snapshot.

**MUST statements:**

- When a bead's current status or assignee differs from the BeadPatch guard, the BeadStore update implementation MUST refuse the BeadPatch with BEAD_RACED.

### Rationale

A stale snapshot must not overwrite a bead that changed after the hook read it.

### Success Criteria

A BeadStore update refuses a BeadPatch with BEAD_RACED whenever the bead's current status or assignee differs from the BeadPatch guard.

### Implementation Notes

This is the 0.4.0 BeadStore adapter contract. The crate defines the guard and port; a separate adapter performs the update.
