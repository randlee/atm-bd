# Decision: atm-bd supported range plus a runtime range check, so an extension never runs on an atm-bd older than it was built for or of another major version

**Status:** Superseded  
**Version:** 0.3.1  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-05  
**Owner:** Rand Lee  
**Decision Date:** 2026-12-03  

---

## ADR-ABD-0005: atm-bd supported range plus a runtime range check, so an extension never runs on an atm-bd older than it was built for or of another major version

**Status:** Superseded  

Superseded 2026-12-05 by ADR-ABD-0006. This decision is kept for history.

### Related Documents

**Requirements:**

- REQ-ABD-0018
- REQ-ABD-0019 (retired)
- REQ-ABD-0020
- REQ-ABD-0021
- REQ-ABD-0022
- REQ-ABD-0023

**Architecture Decisions:**

- ADR-ABD-0002
- ADR-ABD-0006

### Context

atm-bd is the installer and the CLI, and the extensions atm-bd-orchestration and hexide are built on the atm-bd wheel (ADR-ABD-0002). An extension built against one atm-bd version can be installed beside an older atm-bd, and then its hooks, cron and skills run against plumbing that lacks what they were built for.

**Background:**

Forces: Rand Lee ruled at 17:43 PT on 2 Dec 2026 that install must require the latest atm-bd and that every skill must detect an out-of-date atm-bd and refuse until it is upgraded. Rand Lee then ruled (Q11, 2 Dec 2026): "hexide must be upgraded. don't create artificial failures. b) hexide should have a floor based on when it was created." So a newer atm-bd must never make an extension refuse without a reason. Rand Lee then ruled (Q28, 3 Dec 2026, 15:26): "we should use semver for breaking changes": a breaking change to the extension interface or to installed files is a new atm-bd major version, so an extension cannot be assumed to work on a newer major. A hook runs under a 2.5 s timeout and must not depend on the network. pip can upgrade atm-bd or an extension alone. atm-bd-lite ships inside the atm-bd wheel.

**Problem Statement:**

How does an extension guarantee it is installed with an atm-bd at least as new as the one current when it was released, and refuse to run on an older atm-bd or on an atm-bd of a newer major version, without refusing on a newer atm-bd of the same major version?

### Decision

Each extension wheel declares atm-bd as a supported range, `atm-bd>=FLOOR,<N.0.0`, where FLOOR is the newest non-prerelease atm-bd on PyPI when that extension release is created and N is the major version of FLOOR plus one; the extension's release CI fails unless the declared floor equals that version (prereleases do not count). Every hook, cron and skill entry point of an extension calls `atm_bd.require(FLOOR)`, which refuses with ErrorId ATM_BD_VERSION_MISMATCH and remedy `atm-bd install` only when the installed `atm_bd.__version__` is outside that range by PEP 440 ordering; an atm-bd at or above FLOOR and of the same major version never refuses. The check makes no network call. atm-bd-lite makes no check. No SKILL.md frontmatter field carries the version. Keeping each repo installed from the machine's atm-bd is decided in ADR-ABD-0006.

### Rationale

The range makes pip install an atm-bd at least as new as the newest one when the extension was released, and the release CI check ties the floor to that release date, so "latest at install" holds at build time without a network check at run time. Because the range is open up to the next major version, an atm-bd upgrade within a major version never breaks an installed extension, which avoids the artificial failures Rand Lee ruled out (Q11); because a breaking change is a new major version (Q28), stopping the range there refuses only an atm-bd the extension may not work with. The runtime range check catches an atm-bd downgraded below the floor, or upgraded to a new major version outside pip's resolver, at the next hook; it is one version compare, so it adds nothing to the hook budget.

### Consequences

**Positive:**

- An extension never runs on an atm-bd older than its floor or of a newer major version: such a run is refused at the next hook with one error id and one remedy.
- An atm-bd release does not require a new release of each extension, and an atm-bd upgrade within a major version never makes an extension refuse; `atm-bd start` still blocks each repo until it is upgraded or started with `--override` (ADR-ABD-0006).
- Installing an extension brings an atm-bd at least as new as its floor.
- No hook, cron or skill entry point makes a network call for the check, and no SKILL.md field must be written at install.

**Negative:**

- atm-bd and an extension can run at different versions when atm-bd is newer, so atm-bd must stay backward compatible within a major version with the extensions already released.
- An atm-bd major release makes every installed extension refuse until a release of that extension with a floor in the new major ships.
- An agent whose atm-bd is outside an extension's range is blocked until it runs `atm-bd install`.
- Every extension entry point must remember to call `atm_bd.require()` with its floor.

### Alternatives Considered

#### Alternative 1: Exact pin (atm-bd==X.Y.Z) with an equality check

**Description:**

Each extension wheel pins atm-bd exactly, and each entry point refuses when the installed atm-bd differs from the pin (ADR-ABD-0005 version 0.1.0).

**Pros:**

- atm-bd and the extension never run at mixed versions.

**Cons:**

- Every atm-bd upgrade makes every extension refuse until a matching extension release ships.

**Why Rejected:**

Rand Lee (Q11): "don't create artificial failures"; an exact pin fails on any atm-bd upgrade.

#### Alternative 2: Runtime check against PyPI

**Description:**

Each entry point asks PyPI for the newest atm-bd and refuses if the installed one is older.

**Pros:**

- Detects a newer atm-bd release without reinstalling.

**Cons:**

- Needs the network inside a hook timeout.

**Why Rejected:**

A hook must not depend on the network; the release CI check gives "latest" at build time instead.

#### Alternative 3: Floor dependency without a runtime check

**Description:**

Rely on the `atm-bd>=FLOOR` dependency alone.

**Pros:**

- No code in any entry point.

**Cons:**

- An atm-bd downgraded or installed below the floor outside pip's resolver runs the extension unnoticed.

**Why Rejected:**

Rand Lee requires every skill to detect an out-of-date atm-bd and refuse.

#### Alternative 4: Declared version in the installed SKILL.md frontmatter

**Description:**

`atm-bd install <ext>` writes an `atm_bd: X.Y.Z` field into each installed SKILL.md, and the check reads it.

**Pros:**

- The version is visible in each skill file.

**Cons:**

- Install must rewrite every SKILL.md, and hooks and cron have no SKILL.md of their own.

**Why Rejected:**

The floor is fixed when the extension release is created, so the extension passes it to `atm_bd.require()` directly; the field adds an install step and a name to approve for no gain.

#### Alternative 5: Floor with no upper bound (`atm-bd>=FLOOR`)

**Description:**

Each extension wheel declares only `atm-bd>=FLOOR`, and `atm_bd.require()` never refuses an atm-bd at or above the floor (ADR-ABD-0005 version 0.2.0).

**Pros:**

- No atm-bd release, even a new major, makes an extension refuse.

**Cons:**

- An extension runs unchecked on an atm-bd whose extension interface or installed files changed in a breaking way.

**Why Rejected:**

Rand Lee (Q28): "we should use semver for breaking changes"; a new major version is a breaking change, so an extension must not claim to support it before it is released against it.

### Implementation

Source: proposal 'no mixed versions of atm-bd and its extensions' (ab-lead, 2 Dec 2026, share/atm-bd/atm-bd-version-check.md), approved by arch-ai and Rand Lee at 17:43 PT on 2 Dec 2026; revised to the floor model by Rand Lee's Q11 ruling (2 Dec 2026). The error id ATM_BD_VERSION_MISMATCH is approved. REQ-ABD-0019 (SKILL.md `atm_bd` field) is retired. Revised to the supported range by Rand Lee's Q28 ruling (3 Dec 2026, 15:26 and 15:51). Upgrading each repo when the machine upgrades is decided in ADR-ABD-0006. For the installed-file check, whether atm-bd 0.x minor releases count as breaking under semver does not matter, because `atm-bd start` blocks any repo behind the machine's atm-bd (Rand Lee, Q28, 16:10; ADR-ABD-0006); no extra rule is added for 0.x. For `atm_bd.require()`, a 0.x floor such as 0.22.0 gives the range `atm-bd>=0.22.0,<1.0.0`, so an atm-bd 0.23 passes `atm_bd.require()`; this is accepted, and the start gate of ADR-ABD-0006 covers that repo.
