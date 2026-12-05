# Requirement: A lite task hook applies only to tasks of its own repository

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABL-0020: A lite task hook applies only to tasks of its own repository

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- A lite task hook MUST answer not-applicable for a task when its working directory has no file .atm-bd/phase-<phase>.toml for the task's phase.
- A lite task hook MUST answer not-applicable for a task whose task id is not a bead in the bead database of its working directory.

### Rationale

Hooks are registered per team and phase, so a team that works in two repositories sends a task from either repository to the hooks of both. Only the repository that holds the task's bead may handle it. The close hook takes the phase from the bead's metadata `phase_bead` (the phase's root bead id), written by task.assign (REQ-ABL-0003, REQ-ABL-0004).

### Success Criteria

**Acceptance Criteria:**

- [ ] A lite task hook run in a directory with no .atm-bd/phase-<phase>.toml for the task's phase answers not-applicable.
- [ ] For a bead whose metadata `phase_bead` equals the `root` of .atm-bd/phase-a.toml, a task.close request with phase `b` is checked against .atm-bd/phase-a.toml.
- [ ] For a bead with no metadata `phase_bead`, a task.assign request with phase `b` is checked against .atm-bd/phase-b.toml.
- [ ] For two repositories worked by one team, a task whose bead is in repository A yields not-applicable from the lite task hooks registered with repository B's root as cwd.

### Dependencies

**Related:**

- REQ-ABL-0003
- REQ-ABL-0006
- REQ-ABL-0013
- REQ-ABL-0018

### Implementation Notes

Source: bead abd-vjw (2 Dec 2026): registration uses --cwd <repo root>, so the hook decides applicability from ./.atm-bd/phase-<phase>.toml relative to its cwd plus whether the task id is a bead in this repository's database; a same-team task from another repository must not be handled. ADR-068 D5 in atm-core.

Diagram edges covered (ADR-ABD-0003, by decision and label): bead "not a bead in this repo's DB"; bead "bead"; route "no stage: label, or no phase file for metadata.phase".
