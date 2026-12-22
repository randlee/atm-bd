# Requirement: Automated phase bead reads go through the bd collector

**Status:** Approved  
**Version:** 1.0.0  
**Created:** 2026-12-22  
**Last Updated:** 2026-12-22  
**Owner:** Rand Lee  

---

## REQ-ABD-0097: Automated phase bead reads go through the bd collector

**Status:** Approved  

### Requirement Statement

**MUST statements:**

- Every automated bd read MUST run through the bd collector.

### Rationale

The bd collector rewrites the phase's cache file after every successful `bd list`, so routing cron and hook reads through it keeps that file current (phase-m requirements, rule 20; Rand: "it is important that cron and hooks update cached bd").

### Success Criteria

**Acceptance Criteria:**

- [ ] Search the code run by `atm-bd queues`, by cron and by hooks and observe that every bd command that reads beads is issued from `python/atm_bd/collectors/bd.py`.
- [ ] Run cron for a phase with bd answering and observe that `.atm-bd/bead-queues/<root>.beads.json` has a new `read_at`.

### Dependencies

**Related:**

- REQ-ABD-0099
- REQ-ABD-0096