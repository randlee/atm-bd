# Requirement: Leave local files and quality-policy files untouched

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-13  
**Last Updated:** 2026-12-13  
**Owner:** Rand Lee  

---

## REQ-ABD-0074: Leave local files and quality-policy files untouched

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- A repository where the atm-bd-lite skill is installed MUST contain `.claude/project/quality-policy.md`.
- The atm-bd wheel MUST contain the atm-bd-lite skill’s `resources/quality-policy-reference.md` with no repository-specific or downstream project names.

**MUST NOT statements:**

- atm-bd install MUST NOT touch a file whose name contains `.local.`.
- atm-bd install MUST NOT write a repository’s `quality-policy.md`.

### Rationale

The quality policy is mandatory when the atm-bd-lite skill is installed (Rand, 2026-12-15). The filename exclusion comes from ANC-125. The separate repository-file exclusion comes from ANC-127. The atm-bd-lite skill’s `resources/quality-policy-reference.md` shipped in the wheel is a neutral starting point for a repository policy; it is not the repository’s own policy and does not change this exclusion.

### Success Criteria

- [ ] A repository where the atm-bd-lite skill is installed and `.claude/project/quality-policy.md` is absent fails `atm-bd lint`.
- [ ] Inspect the atm-bd wheel and verify the atm-bd-lite skill contains `resources/quality-policy-reference.md` without repository-specific or downstream project names.
- [ ] After `atm-bd install`, a file whose name contains `.local.` is not created, changed, or deleted.
- [ ] After `atm-bd install`, the repository’s `quality-policy.md` is unchanged if present and remains absent if it was absent, including when a reference quality policy is available in the wheel.