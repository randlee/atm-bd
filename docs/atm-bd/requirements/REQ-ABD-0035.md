# Requirement: The roster check warns when the team's roles are not set

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-04  
**Last Updated:** 2026-12-05  
**Owner:** Rand Lee  

---

## REQ-ABD-0035: The roster check warns when the team's roles are not set

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- The roster check MUST return one roster warning for each agent_type in the role table that no team member has.
- The roster check MUST return one roster warning for each planned role holder whose agent_type is not its planned role.

### Rationale

A phase runs well only when its team has the roles its profile expects, such as a qa member that runs the quality-mgr prompt. A wrong roster is worth telling the user about but is not a reason to stop: the team may be completed later, so the check warns and `atm-bd start` and `atm-bd validate` continue. The check lives in the shared core so every profile, including an extension profile, gets it by supplying only its role table.

### Success Criteria

**Acceptance Criteria:**

- [ ] With a role table {qa: quality-mgr, dev: dev} and a team whose members have agent_type dev only, the roster check returns one roster warning naming qa.
- [ ] With the same role table and a team with a qa member and a dev member, the roster check returns no roster warning for the role table.
- [ ] When the phase plan names lead `x` and `x` has agent_type dev, the roster check returns one roster warning naming `x` and lead.
- [ ] When the phase plan names architect `y` and `y` is not a team member, the roster check returns one roster warning naming `y` and architect.
- [ ] With any roster warning, `atm-bd start` and `atm-bd validate` do not refuse and continue.

### Dependencies

**Related:**

- REQ-ABD-0001
- REQ-ABD-0004
- REQ-ABD-0034

### Implementation Notes

Source: Rand Lee, 4 Dec 2026 18:16, relayed by arch-ab 18:20, bead abd-36e: each profile's validate() checks the atm roster against the roles it expects; if the team's roles are not set right it warns and does not block. The check lives in the shared core; each profile supplies only a role table mapping atm agent_type to the prompt it runs. It reads agent_type from `atm members --team <t> --json` and runs from the profile's validate(), which atm-bd start already calls. Reference sketch: missing = role-table agent_types no member has; mismatched = the phase plan's lead and architect whose agent_type is not lead and architect.