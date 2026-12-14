# Requirement: atm-bd lint fails on an installed reference that does not resolve

**Status:** Approved
**Version:** 0.1.0
**Created:** 2026-12-14
**Last Updated:** 2026-12-14
**Owner:** ab-lead

---

## REQ-ABD-0082: atm-bd lint fails on an installed reference that does not resolve

**Status:** Approved

### Requirement Statement

**MUST statements:**

- `atm-bd lint` MUST fail when a reference in an installed profile file does not resolve.
- For each reference that does not resolve, `atm-bd lint` MUST print the line `<file>:<line>: <path>: not found; <remedy>`, where `<remedy>` is `run atm-bd install <profile>` when a profile wheel contains `<path>` and otherwise `fix the reference in <source file>`.

### Rationale

A skill, template or role file that points at a missing file breaks only when an agent follows it, long after install. Checking every reference after install moves that failure to lint, where the file, line and remedy tell the author what to fix (Rand 2026-12-15 01:07 PT: "Yes, this should be added/improvements to atm-bd lint"; lint design rule L2). Placeholders and example blocks are not references, so lint does not guess at text that does not name a repository path.

### Success Criteria

**Acceptance Criteria:**

- Install a profile, delete a file that an installed `.md` file links to with `[text](target)`, run `atm-bd lint`; verify it fails and prints `<file>:<line>: <path>: not found; run atm-bd install <profile>`.
- Add to an installed `.md` file a code span `docs/missing.md` that no wheel contains, run `atm-bd lint`; verify it fails and prints `<file>:<line>: docs/missing.md: not found; fix the reference in <source file>`.
- Add to an installed `.toml` file `template = "<path>"` with a missing path and verify `atm-bd lint` fails; restore it and verify the reference passes.
- Add a placeholder `<name>/x.md`, a `$VAR` path, and a missing path inside a ```text block; verify `atm-bd lint` does not report any of them.

### Dependencies

**Related:**

- REQ-ABD-0080
- ADR-ABD-0008