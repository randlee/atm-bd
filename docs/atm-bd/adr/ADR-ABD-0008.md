# Decision: Keep shared profile resources in a file-only profile-base

**Status:** Proposed  
**Version:** 0.1.0  
**Created:** 2026-12-13  
**Last Updated:** 2026-12-13  
**Owner:** Rand Lee  
**Decision Date:** 2026-12-13  

---

## ADR-ABD-0008: Keep shared profile resources in a file-only profile-base

**Status:** Proposed  

### Related Documents

**Requirements:**

- REQ-ABD-0076 — Specifies profile-base declaration in `profile.toml`.
- REQ-ABD-0077 — Specifies the install checks for profile-base placement and one-copy behavior.
- REQ-ABD-0078 — Specifies upgrade-or-refusal behavior for profiles sharing a profile-base.

### Context

ATM-BD needs a single location for files shared by multiple profiles and a rule for managing changes to that shared location. A6 constrains the design: a profile declares its base with `base = "<base>"` in `profile.toml`; the base contains files only, with no class; and install and upgrade write one copy under `.atm-bd/<base>/`. Profiles sharing a base upgrade together, or an upgrade of only one profile is refused.

### Decision

Keep shared profile resources in a file-only profile-base. Store them in one repository location under `.atm-bd/<base>/`.

### Rationale

Alternatives considered:

- Duplicate shared files in each profile: rejected because A6 requires one copy under `.atm-bd/<base>/`.
- Treat the base as a class: rejected because A6 defines it as files only, with no class.

The file-only profile-base is selected because it meets the one-copy location and declaration constraints.

### Consequences

**Positive:** Shared resources have one repository location under `.atm-bd/<base>/` for all profiles using that base.

**Negative:** Maintaining a shared base requires coordination across its profiles when those shared files change.