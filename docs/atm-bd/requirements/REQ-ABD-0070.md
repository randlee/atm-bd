# Requirement: Install skill files per harness, profile files once, and runtime files only in the wheel

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-13  
**Last Updated:** 2026-12-13  
**Owner:** Rand Lee  

---

## REQ-ABD-0070: Install skill files per harness, profile files once, and runtime files only in the wheel

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- Install MUST copy each of a profile's skill files (every `SKILL.md`, the `references/*.md` and `modes/` files, `agents/`, `registry.yaml`, the shared atm-beads and plan-hardening skills, and the scripts agents run by hand) into `skills/<skill>/` in each harness folder (`.claude/`, `.codex/`, `.cursor/`).
- A repository MUST contain only one set of a profile's role files, formula files, `resources/` files and `policy.toml`, under `.atm-bd/<profile>/` or `.atm-bd/<profile-base>/`, not one set per harness folder.
- Files that install writes under `.atm-bd/` MUST be tracked by Git in the repository.

**MUST NOT statements:**

- Install MUST NOT write a profile's hook implementations, cron implementations, or assignment and close `.j2` templates into the repository; they stay only in the profile's wheel.

### Rationale

This record sets the repository layout of an installed profile. Agents open skill files from their own harness folder, so those are copied per harness; roles, formulas, `resources/` and `policy.toml` are read by atm-bd, so one copy under the profile or profile-base directory is enough. Hook and cron code and the assignment and close templates run from the wheel, and cron passes `{{ templates }}`, the wheel's templates folder. Version 0.2.0 replaces the earlier layout that put templates and skill references under `.atm-bd/<profile>/`. Source anchors: ANC-025, ANC-056, ANC-065, ANC-079, ANC-121, ANC-124, ANC-146. Source of the change: the G7 plan (`plan-final-reports-and-pinning.md`, "What stays copied in each harness folder"), implemented in phase rp sprint rp-3 (PR #355, merged in #361).

### Success Criteria

- After install, each harness folder's `skills/<skill>/` holds the profile's `SKILL.md`, prose, `agents/`, `registry.yaml` and hand-run scripts.
- Role files, formula files, `resources/` files and `policy.toml` appear once, under `.atm-bd/<profile>/` or `.atm-bd/<profile-base>/`, and not in any harness folder.
- No hook implementation, cron implementation, or assignment or close `.j2` template is written into the repository.
- Files written under `.atm-bd/` are tracked by Git.
