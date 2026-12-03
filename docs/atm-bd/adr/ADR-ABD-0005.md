# Decision: atm-bd floor plus a runtime floor check, so an extension never runs on an atm-bd older than it was built for

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-02  
**Last Updated:** 2026-12-02  
**Owner:** Rand Lee  
**Decision Date:** 2026-12-02  

---

## ADR-ABD-0005: atm-bd floor plus a runtime floor check, so an extension never runs on an atm-bd older than it was built for

**Status:** Draft  

### Related Documents

**Requirements:**

- REQ-ABD-0018
- REQ-ABD-0020
- REQ-ABD-0021
- REQ-ABD-0022
- REQ-ABD-0023

**Architecture Decisions:**

- ADR-ABD-0002

### Context

atm-bd is the installer and the CLI, and the extensions atm-bd-orchestration and hexide are built on the atm-bd wheel (ADR-ABD-0002). An extension built against one atm-bd version can be installed beside an older atm-bd, and then its hooks, cron and skills run against plumbing that lacks what they were built for.

**Background:**

Forces: Rand Lee ruled at 17:43 PT on 2 Dec 2026 that install must require the latest atm-bd and that every skill must detect an out-of-date atm-bd and refuse until it is upgraded. Rand Lee then ruled (Q11, 2 Dec 2026): "hexide must be upgraded. don't create artificial failures. b) hexide should have a floor based on when it was created." So a newer atm-bd must never make an extension refuse. A hook runs under a 2.5 s timeout and must not depend on the network. pip can upgrade atm-bd or an extension alone. atm-bd-lite ships inside the atm-bd wheel.

**Problem Statement:**

How does an extension guarantee it is installed with an atm-bd at least as new as the one current when it was released, and refuse to run on an older atm-bd, without refusing on a newer one?

### Decision

Each extension wheel declares atm-bd as a floor, `atm-bd>=FLOOR`, where FLOOR is the newest non-prerelease atm-bd on PyPI when that extension release is created; the extension's release CI fails unless the declared floor equals that version (prereleases do not count). Every hook, cron and skill entry point of an extension calls `atm_bd.require(FLOOR)`, which refuses with ErrorId ATM_BD_VERSION_MISMATCH and remedy `atm-bd upgrade` only when the installed `atm_bd.__version__` is lower than FLOOR by PEP 440 ordering; an equal or newer atm-bd never refuses. The check makes no network call. atm-bd-lite makes no check. No SKILL.md frontmatter field carries the version. This decision adds no mechanism that forces an extension upgrade beyond the floor.

### Rationale

The floor makes pip install an atm-bd at least as new as the newest one when the extension was released, and the release CI check ties the floor to that release date, so "latest at install" holds at build time without a network check at run time. Because the dependency is a floor, an atm-bd upgrade never breaks an installed extension, which avoids the artificial failures Rand Lee ruled out (Q11). The runtime floor check catches an atm-bd downgraded or left behind below the floor at the next hook; it is one version compare, so it adds nothing to the hook budget.

### Consequences

**Positive:**

- An extension never runs on an atm-bd older than its floor: such a run is refused at the next hook with one error id and one remedy.
- An atm-bd release does not require a new release of each extension, and an atm-bd upgrade never makes an extension refuse.
- Installing an extension brings an atm-bd at least as new as its floor.
- No hook, cron or skill entry point makes a network call for the check, and no SKILL.md field must be written at install.

**Negative:**

- atm-bd and an extension can run at different versions when atm-bd is newer, so atm-bd must stay backward compatible with the extensions already released.
- An agent whose atm-bd is below an extension's floor is blocked until it runs `atm-bd upgrade`.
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

### Implementation

Source: proposal 'no mixed versions of atm-bd and its extensions' (ab-lead, 2 Dec 2026, share/atm-bd/atm-bd-version-check.md), approved by arch-ai and Rand Lee at 17:43 PT on 2 Dec 2026; revised to the floor model by Rand Lee's Q11 ruling (2 Dec 2026). The error id ATM_BD_VERSION_MISMATCH is approved. REQ-ABD-0019 (SKILL.md `atm_bd` field) is retired. Whether to force extension upgrades beyond the floor is an open question to arch-ai and is not decided here.