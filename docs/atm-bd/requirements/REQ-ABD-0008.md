# Requirement: Cron reads beads only through the cache

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABD-0008: Cron reads beads only through the cache

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- A phase's cron MUST read beads only through the Cache adapter.

### Rationale

Cron reads many beads within a budget of about 2 s, which live bd calls do not fit; the bd cache serves those reads.

### Success Criteria

**Acceptance Criteria:**

- [ ] Run each cron job with bd on PATH replaced by a wrapper that logs its calls and verify no bead read reaches it.
- [ ] Run each cron job against a filled bd cache with bd removed from PATH and verify it completes.

### Dependencies

**Related:**

- REQ-ABD-0005

### Implementation Notes

Source: design for atm-bd-orchestration #1029 (ab-lead, 2 Dec 2026, share/atm-bd/1029-shared-module-design.md), approved by arch-ai 2 Dec with changes (a) and (b). The Cache adapter moves from atm-bd-orchestration later (approved).

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0002
