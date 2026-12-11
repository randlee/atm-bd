# Requirement: No hook makes a network call

**Status:** Deprecated  
**Version:** 0.1.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-10  
**Owner:** Rand Lee  

---

## REQ-ABD-0006: No hook makes a network call

**Status:** Deprecated  

Deprecated 2026-12-10 by Rand Lee's ruling (relayed by arch-ai): records describe the one implementation that compiles; each profile owns its close hook and atm-bd ships no shared close hook, so the shared sha_exists check is deleted. The statements below are kept for history.

### Requirement Statement

**MUST NOT statements:**

- A hook MUST NOT make a network call.

### Rationale

Worktrees share the main repo's object database and the agent pushes before closing, so `sha_exists` can run locally; a fetch would put the network inside the hook's 2.5 s timeout.

### Success Criteria

**Acceptance Criteria:**

- [ ] Run each hook with git on PATH replaced by a wrapper that logs its arguments, and verify no logged call is fetch, pull, ls-remote or push.
- [ ] Run each hook with network access blocked and verify its reply equals the reply with network access.

### Dependencies

**Related:**

- REQ-ABD-0005

### Implementation Notes

Source: design for atm-bd-orchestration #1029 (ab-lead, 2 Dec 2026, share/atm-bd/1029-shared-module-design.md), approved by arch-ai 2 Dec with changes (a) and (b). Today's atm-bd-lite git_ancestor fetches; that fetch goes when the hook moves onto atm_bd.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0002
