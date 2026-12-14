# Requirement: Profile cron renders assignment and close templates from the profile wheel

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-13  
**Last Updated:** 2026-12-14  
**Owner:** Rand Lee  

---

## REQ-ABD-0071: Profile cron renders assignment and close templates from the profile wheel

**Status:** Draft  

### Requirement Statement

The template folder a profile's cron passes when it renders assignment and close templates.

**MUST statements:**

- When a profile's cron renders an assignment or close `.j2` template with `sc-compose`, it MUST pass `{{ templates }}`, the templates folder of the installed profile wheel whose version is the version named in that profile's `SKILL.md`.

### Rationale

Assignment and close `.j2` templates are no longer written into the repository; they live only in the profile's wheel (REQ-ABD-0070), so a repository-relative template path no longer names them. Passing the templates folder of the wheel selected by the `SKILL.md` version keeps the rendered text matched to the installed profile version. Version 0.2.0 replaces the earlier requirement that skills and agents name repository templates by repo-root-relative paths, and drops the per-harness copy statements for `SKILL.md` and agent files, which REQ-ABD-0070 now states. ATM task-assignment template paths are covered by REQ-ABD-0068. Source anchors: ANC-075, ANC-076, ANC-122. Source of the change: the G7 plan (`plan-final-reports-and-pinning.md`, G7-3 and "What stays copied in each harness folder"), implemented in phase rp sprint rp-3 (PR #355, merged in #361).

### Success Criteria

- Run a profile cron that renders an assignment or close template, and check that the `sc-compose` call passes `{{ templates }}` set to the templates folder of the wheel whose version matches the profile's `SKILL.md` version, and no repository path.

### Related Documents

**Requirements:**

- REQ-ABD-0068
- REQ-ABD-0070
