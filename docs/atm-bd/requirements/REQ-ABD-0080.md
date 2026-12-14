# Requirement: Lint requires identical copies of a path written by several profiles

**Status:** Draft  
**Version:** 0.3.0  
**Created:** 2026-12-13  
**Last Updated:** 2026-12-14  
**Owner:** Rand Lee  

---

## REQ-ABD-0080: Lint requires identical copies of a path written by several profiles

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- When two or more installed profiles write a file at the same real repository path and their copies are not byte-identical, `atm-bd lint` MUST print `<path>: shared copies differ: <profile>=<sha8>, ...; reinstall with matching versions`, listing each of those profiles with the first eight hexadecimal digits of the SHA-256 digest of its copy.

**MUST NOT statements:**

- `atm-bd lint` MUST NOT print a `provided by` message for a real repository path that two or more installed profiles write.

### Rationale

Rand ruled on 2026-12-14 at 07:47 PT, "This won't work: and that no two profiles own the same file. I tell you this every time you list it. There are shared files.", which supersedes ANC-055: several profiles may write the same file, so a path written by more than one installed profile is not a conflict and needs no shared declaration. Such a copy is safe only when every copy is identical; a difference means the profiles were installed at mismatched versions, and the remedy is to reinstall matching versions. Paths are compared as real repository paths, so two profiles writing the same installed file are compared even when their assets lie in different folders. Version 0.2.0 required a shared declaration and reported profile-owned paths written by another profile as conflicts; this version replaces those rules.

### Success Criteria

**Acceptance Criteria:**

- [ ] Install two profiles that both write the same real repository path with identical content, without listing it in `[atm-bd.shared].files`; run `atm-bd lint` and verify it reports nothing for that path.
- [ ] Change one copy so the copies differ; run `atm-bd lint` and verify it prints `<path>: shared copies differ: ...; reinstall with matching versions` naming both profiles with their 8-digit hashes, and no `provided by` message.
