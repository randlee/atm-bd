# Requirement: Bead readiness comes from bd ready, else from the one library calculation

**Status:** Approved  
**Version:** 1.0.0  
**Created:** 2026-12-22  
**Last Updated:** 2026-12-22  
**Owner:** Rand Lee  

---

## REQ-ABD-0092: Bead readiness comes from bd ready, else from the one library calculation

**Status:** Approved  

### Requirement Statement

**MUST statements:**

- When `bd ready` answers, atm-bd MUST report the beads that `bd ready` lists as the ready beads.
- When `bd ready` fails or times out, atm-bd MUST report the beads that `ready_ids` returns for the phase rows as the ready beads, marked `computed`.

**MUST NOT statements:**

- `ready_ids` MUST NOT return a bead whose parent bead is blocked.
- atm-bd code outside `python/atm_bd/ready.py` MUST NOT calculate which beads are ready.

### Rationale

Rand Lee, 20 Dec 2026 (docs/plans/phase-m/requirements.md, readiness rules 1-3 and rule 16): `bd ready` is the source of truth for readiness and there is no other. atm-bd keeps one best calculation in its library, from the phase's data only, used only when `bd ready` gives no answer, and the result says it was computed so a reader knows it is not bd's answer. A blocked parent is its first check because a blocked parent blocks all of its children. Copies of the calculation elsewhere (`cron_collect.ready_beads`, the inline copy in `close_parents`, the `queues.py` sprint rules) drift from bd and from each other, so no other code calculates readiness. A blocker outside the phase is not in the phase rows and is ignored; `bd claim` still refuses such a bead.

### Success Criteria

**Acceptance Criteria:**

- [ ] A collector test with `bd ready` answering shows the ready beads equal to the `bd ready` output.
- [ ] A collector test with `bd ready` timing out shows the ready beads equal to `ready_ids` of the phase rows and the readiness source `computed`.
- [ ] A `ready_ids` test with a blocked parent bead shows none of its children returned.
- [ ] A search of atm-bd's code finds no readiness calculation outside `python/atm_bd/ready.py`.

### Dependencies

**Related:**

- REQ-ABD-0031