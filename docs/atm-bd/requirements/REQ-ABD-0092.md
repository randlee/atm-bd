# Requirement: Queues readiness comes from bd ready, else from the one library calculation

**Status:** Approved  
**Version:** 1.1.0  
**Created:** 2026-12-22  
**Last Updated:** 2026-12-22  
**Owner:** Rand Lee  

---

## REQ-ABD-0092: Queues readiness comes from bd ready, else from the one library calculation

**Status:** Approved  

### Requirement Statement

**MUST statements:**

- When `bd ready` answers, `atm-bd queues` MUST report the beads that `bd ready` lists as the ready beads.
- When `bd ready` fails or times out, `atm-bd queues` MUST report the beads that `ready_ids` returns for the phase rows as the ready beads, marked `computed`.

**MUST NOT statements:**

- `ready_ids` MUST NOT return a bead whose parent bead is blocked.
- atm-bd code outside `python/atm_bd/ready.py` MUST NOT contain a readiness calculation.

### Rationale

Rand Lee, 20 Dec 2026 (docs/plans/phase-m/requirements.md, readiness rules 1-3 and rule 16): `bd ready` is the source of truth for readiness and there is no other. atm-bd keeps one best calculation in its library, from the phase's data only, used only when `bd ready` gives no answer, and the result says it was computed so a reader knows it is not bd's answer. A blocked parent is its first check because a blocked parent blocks all of its children. Copies of the calculation elsewhere (`cron_collect.ready_beads`, the inline copy in `close_parents`, the `queues.py` sprint rules) drift from bd and from each other, so no other code calculates readiness. A blocker outside the phase is not in the phase rows and is ignored; `bd claim` still refuses such a bead. Revision 1.1.0 (Rand Lee, 22 Dec 2026, "records aligned with implementation" and the ruling that cron readiness is approximate): the first two statements bind `atm-bd queues` only; the lite cron never runs `bd ready` and takes its ready beads from `ready_ids` on the rows its tick read (REQ-ABL-0044), so cron and queues may differ for a blocker outside the phase. Deciding whether a parent bead can close because its children are closed (`cron_collect.close_parents`) is not a readiness calculation; it takes blockers from `ready.blockers`.

### Success Criteria

**Acceptance Criteria:**

- [ ] A queues collector test with `bd ready` answering shows the ready beads equal to the `bd ready` output.
- [ ] A queues collector test with `bd ready` timing out shows the ready beads equal to `ready_ids` of the phase rows and the readiness source `computed`.
- [ ] A `ready_ids` test with a blocked parent bead shows none of its children returned.
- [ ] A search of atm-bd's code finds no readiness calculation outside `python/atm_bd/ready.py`.

### Dependencies

**Related:**

- REQ-ABD-0031
- REQ-ABL-0044