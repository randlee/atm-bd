# Requirement: Lite task.close follows H8

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-06  
**Last Updated:** 2026-12-06  
**Owner:** Rand Lee

## REQ-ABL-0027: Lite task.close follows H8

### Requirement Statement

For a completed close in a phase configured for `atm-bd-lite`, the hook MUST verify that the task bead is closed. If it is not closed, it MUST refuse the close with `BEAD_NOT_CLOSED`. If the bead is closed, it MUST pass the close through, including when checking or assigning ready work fails.

### Success Criteria

- [ ] A completed close for an open bead is refused with `BEAD_NOT_CLOSED` and the remedy to close the bead first.
- [ ] A completed close for a closed bead passes through, including when the ready check or assignment command fails.

### Related Documents

- ANC-003
- REQ-ABL-0004

### Source

Rand's H8 ruling, 2026-12-06 16:00 PT, relayed by ab-lead: the close hook verifies that bd closed the bead and rejects if it did not; after a successful verification it checks ready work and any follow-on failure does not block the close.
