# Decision: Exact atm-bd pin plus a runtime version check, so atm-bd and its extensions never run at mixed versions

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  
**Decision Date:** 2026-12-02  

---

## ADR-ABD-0005: Exact atm-bd pin plus a runtime version check, so atm-bd and its extensions never run at mixed versions

**Status:** Draft  

### Related Documents

**Requirements:**

- REQ-ABD-0018
- REQ-ABD-0019
- REQ-ABD-0020
- REQ-ABD-0021
- REQ-ABD-0022

**Architecture Decisions:**

- ADR-ABD-0002

### Context

atm-bd is the installer and the CLI, and the extensions atm-bd-orchestration and hexide are built on the atm-bd wheel (ADR-ABD-0002). An extension built against one atm-bd version can be installed or upgraded beside another, and then its hooks, cron and skills run against plumbing they were not built for.

**Background:**

Forces: Rand Lee ruled at 17:43 PT on 2 Dec 2026 that install must require the latest atm-bd and that every skill must detect an out-of-date atm-bd and refuse until it is upgraded. A hook runs under a 2.5 s timeout and must not depend on the network. pip can upgrade atm-bd or an extension alone. atm-bd-lite ships inside the atm-bd wheel.

**Problem Statement:**

How does an extension guarantee it is installed with the newest atm-bd, and how does it refuse to run when the installed atm-bd differs from the one it was built against?

### Decision

Each extension wheel pins atm-bd exactly as `atm-bd==X.Y.Z`; the extension's release CI writes the pin and fails unless X.Y.Z is the newest non-prerelease atm-bd on PyPI at build time (prereleases do not count). `atm-bd install <ext>` writes `atm_bd: X.Y.Z` into each installed SKILL.md frontmatter (field name provisional, pending Rand Lee). Every hook, cron and skill entry point of an extension calls `atm_bd.require()` with that declared version, which refuses with ErrorId ATM_BD_VERSION_MISMATCH and remedy `atm-bd upgrade` when the installed `atm_bd.__version__` differs, with no network call. atm-bd-lite makes no check.

### Rationale

The exact pin makes pip deliver atm-bd and the extension together at matching versions, and the release CI check makes that version the newest, so "latest" is guaranteed at build time rather than by a network check at run time. The runtime equality check catches a later pip upgrade of only one side at the next hook. It is one string compare, so it adds nothing to the hook budget.

### Consequences

**Positive:**

- atm-bd and an extension never run at mixed versions: a one-sided upgrade is refused at the next hook with one error id and one remedy.
- Installing an extension brings the newest atm-bd.
- No hook, cron or skill entry point makes a network call for the check.

**Negative:**

- Every atm-bd release requires a new release of each extension before that extension installs with it, since the pin is exact.
- An agent whose atm-bd was upgraded alone is blocked until it runs `atm-bd upgrade`.
- Every extension entry point must remember to call `atm_bd.require()`, and the SKILL.md frontmatter field name may still change.

### Alternatives Considered

#### Alternative 1: Range dependency (atm-bd>=X.Y.Z)

**Description:**

Each extension declares a minimum atm-bd version.

**Pros:**

- An atm-bd release does not force an extension release.

**Cons:**

- atm-bd and the extension can run at mixed versions.

**Why Rejected:**

Rand Lee requires no mixed versions and the latest atm-bd at install.

#### Alternative 2: Runtime check against PyPI

**Description:**

Each entry point asks PyPI for the newest atm-bd and refuses if the installed one is older.

**Pros:**

- Detects a newer atm-bd release without reinstalling.

**Cons:**

- Needs the network inside a hook timeout.

**Why Rejected:**

A hook must not depend on the network; the release CI check gives "latest" at build time instead.

#### Alternative 3: Exact pin without a runtime check

**Description:**

Rely on the exact pin alone.

**Pros:**

- No code in any entry point.

**Cons:**

- A pip upgrade of only one side leaves mixed versions running unnoticed.

**Why Rejected:**

Rand Lee requires every skill to detect an out-of-date atm-bd and refuse.

### Implementation

Source: proposal 'no mixed versions of atm-bd and its extensions' (ab-lead, 2 Dec 2026, share/atm-bd/atm-bd-version-check.md), approved by arch-ai and Rand Lee at 17:43 PT on 2 Dec 2026. The error id ATM_BD_VERSION_MISMATCH is approved; the SKILL.md field name `atm_bd` is provisional.