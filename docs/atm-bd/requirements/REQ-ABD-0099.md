# Requirement: Every bd query is scoped by a phase or bead filter

**Status:** Approved  
**Version:** 1.0.0  
**Created:** 2026-12-22  
**Last Updated:** 2026-12-22  
**Owner:** Rand Lee  

---

## REQ-ABD-0099: Every bd query is scoped by a phase or bead filter

**Status:** Approved  

### Requirement Statement

**MUST statements:**

- Every bd query MUST carry a phase filter or a bead filter.

### Rationale

The beads database is about 1 GB, and an unfiltered query reads all of it, which is too slow for cron and hook budgets (phase-m requirements, rules 4 and 6).

### Success Criteria

**Acceptance Criteria:**

- [ ] Search the code of atm-bd for bd commands that read beads and observe that each one carries a phase filter or a bead filter.

### Dependencies

**Related:**

- REQ-ABD-0097