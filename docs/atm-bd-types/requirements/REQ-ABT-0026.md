# Requirement: Match hook assignees by agent name and team

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-17  
**Last Updated:** 2026-12-17  
**Owner:** Rand Lee  

---

## REQ-ABT-0026: Match hook assignees by agent name and team

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- The `same_agent` function MUST return true exactly when a non-empty bead assignee identifies the candidate agent by both name and team, treating a bare bead assignee as belonging to the hook team.

### Rationale

Matching only an agent name accepts an assignee from the wrong team. A bare bead assignee uses the hook's team, as specified by the eight-row table in hexide-bd#311.

### Success Criteria

- Run `test_same_agent` with the eight cases from hexide-bd#311 and verify each result:

  | Bead assignee | Caller | Expected |
  | --- | --- | --- |
  | `comp` | `comp@sc-compose` | pass-through |
  | `comp@sc-compose` | `comp@sc-compose` | pass-through |
  | `comp@hermes` | `comp@hermes` | pass-through |
  | `comp` | `comp@hermes` | refused |
  | `comp@sc-compose` | `comp@hermes` | refused |
  | `comp@hermes` | `comp@sc-compose` | refused |
  | `comp` | `other@sc-compose` | refused |
  | (unassigned) | `comp@sc-compose` | refused |
