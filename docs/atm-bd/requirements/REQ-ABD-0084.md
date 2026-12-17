# Requirement: Shared profile hook router

**Status:** Approved  
**Version:** 1.0.0  
**Created:** 2026-12-17  
**Last Updated:** 2026-12-17  
**Owner:** Rand Lee  

---

## REQ-ABD-0084: Shared profile hook router

**Status:** Approved  

### Requirement Statement

**MUST statements:**

- atm-bd MUST dispatch `task.assign`, `task.start`, and `task.close` through one core router.
- Each profile MUST supply its own route table.
- Each profile MUST supply the validation model named by each of its routes.
- Each profile MUST supply the handler script named by each of its routes.

### Rationale

A shared router removes repeated routing code while profiles retain their own behavior.

### Success Criteria

- [ ] Exercise all three task hooks and confirm that the core router dispatches them.
- [ ] Inspect each profile's route table and resolve its declared models and scripts from that profile.
