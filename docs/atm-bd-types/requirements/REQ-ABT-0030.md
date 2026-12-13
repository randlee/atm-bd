# Requirement: Plan checks use the top-level phase root

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-12  
**Last Updated:** 2026-12-12  
**Owner:** Rand Lee  

---

## REQ-ABT-0030: Plan checks use the top-level phase root

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- Plan checks MUST take the plan root bead only from the phase file's top-level `root`.
- Plan export MUST take the plan root bead only from the phase file's top-level `root`.
- When the phase file has no top-level `root`, start and verify MUST skip plan checks.
- When the phase file has no top-level `root`, plan export MUST refuse.

### Rationale

The `[plugin].root` setting can be a worktree directory and is not a plan root bead (abd-03zc).

### Success Criteria

**Acceptance Criteria:**

- [ ] With a top-level `root` containing a bead ID and `[plugin].root` containing a directory, plan checks and plan export use the top-level bead ID.
- [ ] With no top-level `root` and `[plugin].root` containing a directory, start and verify skip plan checks and plan export refuses.
