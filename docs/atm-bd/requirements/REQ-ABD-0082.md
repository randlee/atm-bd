# Requirement: atm-bd lint fails on an installed reference that does not resolve

**Status:** Approved
**Version:** 0.4.0
**Created:** 2026-12-14
**Last Updated:** 2026-12-15
**Owner:** ab-lead

---

## REQ-ABD-0082: atm-bd lint fails on an installed reference that does not resolve

**Status:** Approved

### Requirement Statement

**MUST statements:**

- `atm-bd lint` MUST fail when a reference in an installed profile file or a required repository reference does not resolve.
- For each reference that does not resolve, `atm-bd lint` MUST print its prescribed diagnostic.
- `atm-bd lint` MUST fail when an expansion of a placeholder reference does not resolve.
- For each installed profile that installs the atm-beads skill and has no file `.atm-bd/<profile>/resources/pour.md`, `atm-bd lint` MUST fail with the line `POUR_FILE_MISSING: <profile>: .atm-bd/<profile>/resources/pour.md not found; <remedy>`, where `<remedy>` is `run atm-bd install <profile>` when that profile's wheel contains `resources/pour.md` and otherwise `add resources/pour.md to the <profile> profile wheel`.

### Rationale

A skill, template or role file that points at a missing file breaks only when an agent follows it, long after install. Checking every reference after install moves that failure to lint, where the file, line and remedy tell the author what to fix (Rand 2026-12-14 01:07 PT: "Yes, this should be added/improvements to atm-bd lint"; lint design rule L2). `<harness>` and `<profile>` name a known set of folders, so lint checks every expansion instead of skipping them (Rand 2026-12-14: "I don't want the tool to 'treat' it as a placeholder and skip it"; "<harness> would be populated based on the harness, and the <profile> should be replaced w/ current profile by lint tool"). Every profile that installs the atm-beads skill needs its pour.md, because that skill follows it (Rand 2026-12-14: "the pour.md file became mandatory for every profile including the /atm-beads skill"). `$VAR` paths and example blocks do not name a repository path, so lint does not guess at them. Required repository references are declared by skills as described in REQ-ABD-0083.

### Success Criteria

**Acceptance Criteria:**

- Install a profile, delete a file that an installed `.md` file links to with `[text](target)`, run `atm-bd lint`; verify it fails and prints `<file>:<line>: <path>: not found; run atm-bd install <profile>`.
- Add to an installed `.md` file a code span `docs/missing.md` that no wheel contains, run `atm-bd lint`; verify it fails and prints `<file>:<line>: docs/missing.md: not found; fix the reference in <source file>`.
- Add to an installed `.toml` file `template = "<path>"` with a missing path and verify `atm-bd lint` fails; restore it and verify the reference passes.
- Add a `$VAR` path and a missing path inside a ```text block; verify `atm-bd lint` does not report either of them.
- With two installed profiles, one of them missing `.atm-bd/<profile>/resources/pour.md`, add the reference `.atm-bd/<profile>/resources/pour.md` to an installed `.md` file, run `atm-bd lint`; verify it fails and names the profile missing the file.
- Add the reference `<harness>/skills/x/SKILL.md` to an installed file under `.codex`, create only `.claude/skills/x/SKILL.md`, run `atm-bd lint`; verify it fails, then create `.codex/skills/x/SKILL.md` and verify the reference passes.
- Remove `.atm-bd/<profile>/resources/pour.md` from an installed profile that installs the atm-beads skill, run `atm-bd lint`; verify it fails and prints `POUR_FILE_MISSING: <profile>: .atm-bd/<profile>/resources/pour.md not found; run atm-bd install <profile>`.
- Remove a repository file declared by an installed skill; verify lint fails with the typed diagnostic and remedy described in REQ-ABD-0083.

### Dependencies

**Related:**

- REQ-ABD-0080
- REQ-ABD-0083
- ADR-ABD-0008
