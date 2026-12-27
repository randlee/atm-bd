# Requirement: atm-bd queues reports a missing or unlabeled phase root

**Status:** Approved  
**Version:** 1.0.0  
**Created:** 2026-12-22  
**Last Updated:** 2026-12-22  
**Owner:** Rand Lee  

---

## REQ-ABD-0096: atm-bd queues reports a missing or unlabeled phase root

**Status:** Approved  

### Requirement Statement

**MUST statements:**

- `atm-bd queues` MUST set the root state of the phase root to ok when the phase-scoped bd list holds the phase root; otherwise, when that list succeeded or no phase bead cache file exists, from one `bd show <root>`; otherwise to ok when the cached rows hold the phase root and to undetermined when they do not.
- When the root state is missing or unlabeled, `atm-bd queues` MUST report that root state with its root fix.

### Rationale

Rule 19 of `docs/plans/phase-m/requirements.md` requires the phase root to be checked with `bd show <root>` and a missing or unlabeled root to be reported with its fix, so the reader can repair the root. When no phase bead cache file exists, `bd show <root>` runs beside the list so it costs no extra time; with a cache file it runs only when the list succeeded without the root, in the time left. An undetermined root is not reported as missing or unlabeled because the check did not answer.

### Success Criteria

**Acceptance Criteria:**

- [ ] With the phase root absent from bd, run `atm-bd queues` and observe that it reports the root state missing with its root fix.
- [ ] With the phase root present but without its `phase-<x>` label, run `atm-bd queues` and observe that it reports the root state unlabeled with the command `bd update <root> --add-label phase-<x>`.
- [ ] With the phase root present and labeled, run `atm-bd queues` and observe that no root fix is reported.

### Dependencies

**Related:**

- REQ-ABD-0083
- REQ-ABD-0091