# Requirement: Install profile agents in every supported harness and render cron templates from the profile wheel

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-13  
**Last Updated:** 2026-12-14  
**Owner:** Rand Lee  

---

## REQ-ABD-0071: Install profile agents in every supported harness and render cron templates from the profile wheel

**Status:** Draft  

### Requirement Statement

Copies of profile agent files in each supported harness, and the template folder a profile's cron passes when it renders assignment and close templates.

**MUST statements:**

- A copy of each profile agent file MUST be installed in `agents/` inside each supported harness.
- When a profile's cron renders an assignment or close `.j2` template with `sc-compose`, it MUST pass `{{ templates }}`, the templates folder of the installed profile wheel whose version is the version named in that profile's `SKILL.md`.

### Rationale

Assignment and close `.j2` templates are no longer written into the repository; they live only in the profile's wheel (REQ-ABD-0070), so a repository-relative template path no longer names them. Passing the templates folder of the wheel selected by the `SKILL.md` version keeps the rendered text matched to the installed profile version. Version 0.2.0 replaces the earlier requirement that skills and agents name repository templates by repo-root-relative paths. The harness-level copy of each agent file stays here: REQ-ABD-0070 covers `SKILL.md` and the skill's own `agents/` folder under `skills/<skill>/`, not `<harness>/agents/`. ATM task-assignment template paths are covered by REQ-ABD-0068. Source anchors: ANC-075, ANC-076, ANC-122. Source of the change: the G7 plan (`plan-final-reports-and-pinning.md`, G7-3 and "What stays copied in each harness folder"), implemented in phase rp sprint rp-3 (PR #355, merged in #361).

### Success Criteria

- Install a profile and check that each supported harness holds a copy of each profile agent file under `agents/` (for example `.claude/agents/example.md`).
- Run a profile cron that renders an assignment or close template, and check that the `sc-compose` call passes `{{ templates }}` set to the templates folder of the wheel whose version matches the profile's `SKILL.md` version, and no repository path.

### Related Documents

**Requirements:**

- REQ-ABD-0068
- REQ-ABD-0070

### Implementation Notes

The two requirements correspond to ANC-076 and ANC-122, respectively. ANC-075 (`SKILL.md` in each harness's `skills/`) is covered by REQ-ABD-0070 s1. The supported harnesses are `.claude`, `.codex`, and `.cursor`; their agent directories are `.claude/agents/`, `.codex/agents/`, and `.cursor/agents/`.
