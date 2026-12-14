# Requirement: Phase bead validation

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-14  
**Last Updated:** 2026-12-14  
**Owner:** Rand Lee  

---

## REQ-ABD-0084: Phase bead validation

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- `atm-bd verify --phase <x>` MUST fail when any bead of the selected phase, including a closed bead, does not satisfy its bead model.
- When run without the test-only `--no-doctor` option, `atm-bd verify --phase <x>` MUST fail unless `bd doctor` reports PASS.
- `atm-bd verify --phase <x>` MUST fail when a closed bead omits a lifecycle-required `worktree`, `branch`, `commit` or `pr` field.

### Rationale

Rand's 19:22 ruling requires the orchestration plan validation checks in atm-bd-lite. Rand's 13:13–13:17 rulings require `bd doctor` to pass and closed beads to be validated.

### Success Criteria

**Acceptance Criteria:**

- [ ] Provide a bead of the selected phase that violates its profile's Pydantic model and verify the command fails, then provide a valid bead and verify that model check passes.
- [ ] Supply a `bd doctor` report containing an error or no passing result and verify the command fails; supply a PASS report and verify the doctor check passes.
- [ ] Supply a closed development bead without `commit` or `pr` and verify the command fails; supply the fields required by its lifecycle and verify that check passes.

### Implementation Notes

Source: phase-b sprint b-1 deliverables 1–4 and 10, Rand's 19:22 ruling and 13:13–13:17 rulings, recorded in `abd-b-1` and `/Users/randlee/.config/atm/share/atm-bd/plan-phase-b.md`.
