# Requirement: Per-skill requirements for install, lint and compile

**Status:** Approved  
**Version:** 0.1.0  
**Created:** 2026-12-15  
**Last Updated:** 2026-12-15  
**Owner:** ab-lead  

---

## REQ-ABD-0083: Per-skill requirements for install, lint and compile

**Status:** Approved  

### Requirement Statement

A skill with no requirements may omit its requirements table.

**MUST statements:**

- `atm-bd install` MUST support the requirements table.
- `atm-bd lint` MUST support the requirements table.
- `atm-bd compile` MUST support the requirements table.
- When a requirements table cannot be parsed, the command reading it MUST report a typed error with a remedy.
- When a required repository file declared in a requirements table is missing, `atm-bd install` MUST warn with the skill name, the missing path, the declared reason, and the reference copy path when declared.
- When a required skill declared in a requirements table is missing, `atm-bd install` MUST refuse installation with the declared install command expanded for each harness.
- When a required repository file declared by any installed skill is missing, `atm-bd lint` and `atm-bd compile` MUST report a typed error with a remedy to add the file or copy its declared reference.
- `atm-bd lint` MUST allow declared runtime paths to be absent.
- When a code span contains a command followed by arguments, `atm-bd lint` MUST check the command path token rather than the entire span as a path.
- `atm-bd lint` MUST resolve skill-owned relative references using the reference resolution order.
- The readers MUST obtain declared requirements from skill tables rather than a central profile, path or message list.

### Rationale

Skills declare their own requirements so installation can advise users and lint and compilation can identify missing repository files without central per-skill constants.

### Success Criteria

The commands handle absent, malformed and populated skill tables and report missing requirements as specified above.