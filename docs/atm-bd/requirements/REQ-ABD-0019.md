# Requirement: Install records the atm-bd version in the installed SKILL.md

**Status:** Deprecated  
**Version:** 0.2.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  

---

## REQ-ABD-0019: Install records the atm-bd version in the installed SKILL.md

**Status:** Deprecated  

### Requirement Statement

Retired 2026-12-02: this record no longer binds. Under the floor model (ADR-ABD-0005 version 0.2.0) each extension passes its atm-bd floor to `atm_bd.require()` directly, so `atm-bd install <ext>` writes no `atm_bd` field into any SKILL.md. The statement below is kept for history only.

**MUST statements:**

- `atm-bd install <ext>` MUST write `atm_bd: X.Y.Z` into the frontmatter of each installed SKILL.md of the extension, where X.Y.Z is the version of the extension's atm-bd pin.

### Rationale

The installed SKILL.md carries the declared version that `atm_bd.require()` compares at run time, so the check needs no network call and no wheel metadata read.

### Success Criteria

**Acceptance Criteria:**

- [ ] Install an extension whose wheel pins `atm-bd==X.Y.Z` with `atm-bd install <ext>` and verify each installed SKILL.md frontmatter holds `atm_bd: X.Y.Z`.

### Dependencies

**Related:**

- ADR-ABD-0005

### Implementation Notes

Source: proposal 'no mixed versions of atm-bd and its extensions' (ab-lead, 2 Dec 2026, share/atm-bd/atm-bd-version-check.md), approved by arch-ai; Rand Lee 17:43 PT on 2 Dec 2026: install must require the latest atm-bd, and every skill must detect an out-of-date atm-bd and refuse until it is upgraded. The frontmatter field name `atm_bd` is PROVISIONAL, pending Rand Lee's approval; if it changes, this record and the definition of declared version change with it.

Retired by ruling (Rand Lee, Q11, 2 Dec 2026): "hexide must be upgraded. don't create artificial failures. b) hexide should have a floor based on when it was created." The SKILL.md field is dropped.

### Related Documents

**Architecture Decisions:**

- ADR-ABD-0002
- ADR-ABD-0005