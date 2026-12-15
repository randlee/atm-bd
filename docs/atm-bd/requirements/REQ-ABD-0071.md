# Requirement: Install profile skills and agents in every supported harness with repository-relative template paths

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-13  
**Last Updated:** 2026-12-13  
**Owner:** Rand Lee  

---

## REQ-ABD-0071: Install profile skills and agents in every supported harness with repository-relative template paths

**Status:** Draft  

### Requirement Statement

Copies of profile skills and agents, and template paths named by those files.

**MUST statements:**

- Each profile skill's `SKILL.md` MUST be installed in the `skills/` directory of each supported harness.
- A copy of each profile agent file MUST be installed in `agents/` inside each supported harness.
- When atm-bd installs a skill that supplies `requires.toml`, it MUST install that file beside the skill's `SKILL.md` in each supported harness.
- A profile skill or agent that calls `sc-compose` MUST use a repo-root-relative path naming a repository template.

### Rationale

The copies let each supported harness use the profile skills and agents, whose template references resolve from the repository root. A skill with requirements supplies its own `requires.toml`; skills without requirements may omit it. ATM task-assignment template paths are covered by REQ-ABD-0068.

### Success Criteria

- Review the installed files and paths named by profile skills and agents against the four statements above.
- Install a skill with `requires.toml`; verify each supported harness has that file beside the skill’s `SKILL.md`.

### Related Documents

**Requirements:**

- REQ-ABD-0068


### Implementation Notes

The three requirements correspond to ANC-075, ANC-076, and ANC-122, respectively. The supported harnesses are `.claude`, `.codex`, and `.cursor`; their skill directories are `.claude/skills/`, `.codex/skills/`, and `.cursor/skills/`, and their agent directories are `.claude/agents/`, `.codex/agents/`, and `.cursor/agents/`.
