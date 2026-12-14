# Requirement: Install skill files per harness, profile files once, and hook and cron code only in the wheel

**Status:** Draft  
**Version:** 0.3.0  
**Created:** 2026-12-13  
**Last Updated:** 2026-12-15  
**Owner:** Rand Lee  

---

## REQ-ABD-0070: Install skill files per harness, profile files once, and hook and cron code only in the wheel

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- Install MUST copy each of a profile's skill files (every `SKILL.md`, the `resources/`, `references/*.md` and `modes/` files, `agents/`, `registry.yaml`, the shared atm-beads and plan-hardening skills, and the scripts agents run by hand) into `skills/<skill>/` in each harness folder (`.claude/`, `.codex/`, `.cursor/`).
- A repository MUST contain only one set of a profile's role files, formula files, template files and `policy.toml`, copied from the profile's wheel at the version the repository's `SKILL.md` selects, under `.atm-bd/<profile>/` or `.atm-bd/<profile-base>/` (template files in its `templates/` folder), not one set per harness folder.
- Files that install writes under `.atm-bd/` MUST be tracked by Git in the repository.

**MUST NOT statements:**

- Install MUST NOT write a profile's hook implementations or cron implementations into the repository; they stay only in the profile's wheel.

### Rationale

This record sets the repository layout of an installed profile. Agents open skill files from their own harness folder, so those are copied per harness; roles, formulas, templates and `policy.toml` are read by atm-bd, sc-compose and `atm task assign`, so one copy under the profile or profile-base directory is enough. Skills and agents name each template by a path relative to the repository root (ANC-122, ANC-123), so every template file, including the assignment and close `.j2` templates, is copied into `.atm-bd/<profile>/templates/` (ANC-056). Hook and cron code runs from the wheel. Version 0.2.0 replaced the earlier layout that put skill references under `.atm-bd/<profile>/`. Version 0.3.0 restores repository copies of every template file: ANC-140 keeps repository copies of formula and template files until sc-compose's drop-in support is tested after its release, and Rand Lee ruled on 2026-12-15 00:36 PT: "b) we need to keep repo copies until sc-compose released and tested". Source anchors: ANC-025, ANC-056, ANC-057, ANC-065, ANC-079, ANC-121, ANC-122, ANC-123, ANC-124, ANC-140, ANC-146. Source of the change: the G7 plan (`plan-final-reports-and-pinning.md`, "What stays copied in each harness folder"), implemented in phase rp sprint rp-3 (PR #355, merged in #361).

### Success Criteria

- After install, each harness folder's `skills/<skill>/` holds the profile's `SKILL.md`, prose, `agents/`, `registry.yaml` and hand-run scripts.
- Role files, formula files, template files and `policy.toml` appear once, under `.atm-bd/<profile>/` or `.atm-bd/<profile-base>/`, and not in any harness folder.
- Every template file of the profile, including the assignment and close `.j2` templates, is in `.atm-bd/<profile>/templates/` (or `.atm-bd/<profile-base>/templates/`) and matches the wheel at the `SKILL.md` version.
- No hook implementation or cron implementation is written into the repository.
- Files written under `.atm-bd/` are tracked by Git.
