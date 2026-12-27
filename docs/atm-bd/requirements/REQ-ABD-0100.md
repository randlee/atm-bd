# Requirement: atm-bd queues collects phase data in parallel from git and the cache

**Status:** Approved  
**Version:** 1.0.0  
**Created:** 2026-12-22  
**Last Updated:** 2026-12-22  
**Owner:** Rand Lee  

---

## REQ-ABD-0100: atm-bd queues collects phase data in parallel from git and the cache

**Status:** Approved  

### Requirement Statement

**MUST statements:**

- Each run of `atm-bd queues` MUST run its queues tasks concurrently.
- While the phase integration branch is not merged into the base branch, the git collector MUST report as stack layers exactly the branches whose history contains the phase integration branch and that are not merged into it or into the base branch.
- The git collector MUST report an issue `<branch> not pushed` for each stack layer that has no `origin` ref.
- When the phase bead cache file exists, the git collector MUST take the phase start commit from it.

### Rationale

Collectors run in parallel so one slow source never hides the others. Layers are found from git ancestry rather than by branch-name prefix or a worktree scan, which works for repositories not hosted on GitHub; a profile may give hints but need not configure queues. The phase start commit never changes once a phase starts, so reading it from the cache file lets git run beside bd instead of waiting for it.

### Success Criteria

**Acceptance Criteria:**

- [ ] A test with a bd collector that blocks until the atm and host collectors have finished passes without deadlock.
- [ ] A test with a repository holding branches based on the integration branch, one pushed and one not, plus an unrelated branch with a matching name prefix, checks that only the based branches are listed as layers and that only the unpushed one is reported as `<branch> not pushed`.
- [ ] A test with a phase bead cache file present and a bd collector that never returns checks that the git collector still receives the phase start commit.

### Dependencies

Source: docs/plans/phase-m/requirements.md rules 10, 12 and 21.