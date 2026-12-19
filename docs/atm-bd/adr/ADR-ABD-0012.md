# Decision: Consumers may patch or override installed files, and install warns about each local change

**Status:** Approved  
**Version:** 1.0.0  
**Created:** 2026-12-19  
**Last Updated:** 2026-12-19  
**Owner:** Rand Lee  
**Decision Date:** 2026-12-19  

---

## ADR-ABD-0012: Consumers may patch or override installed files, and install warns about each local change

**Status:** Approved  

### Related Documents

**Requirements:**

- REQ-ABD-0092
- REQ-ABD-0061
- REQ-ABD-0063

**Architecture Decisions:**

- ADR-ABD-0001
- ADR-ABD-0006

### Context

atm-bd installs files from its packages into each consumer repository: skill, hook and cron files and role files. A consumer that hits a bug in one of those files, or needs different behaviour, has two ways out today: wait for an atm-bd release, or edit the installed copy. Today the next `atm-bd install` replaces an edited copy and prints `<path> was edited locally; replaced.` (REQ-ABD-0058), so the consumer's patch is lost without the consumer choosing that.

Forces: a consumer must be able to fix its own problem at once, without waiting for a release; a local fix must not be lost without the consumer seeing it; the fix should flow back upstream so that every consumer gets it and the local copy can return to the default; and atm-bd must still be able to upgrade the files it owns.

Rand Lee, 19 Dec 2026, verbatim: "we want to allow consumers to 'change' or register their own version of things when possible. Any local override/change w/ respect to the default must be warned when installing upgraded version."; "this was one of the fundemental requirements of atm-bd"; "any file that can be changed/overidden on consumer repo must at a minimum warn. if it would be overwritten, there should be an --overwrite flag used."; "the goal is consumers can fix their own issues, file gh issue or pr to atm-bd (or hexide) w/ the patch and it will get cleaned up on next install".

### Decision

A consumer repository may change any file that `atm-bd install` writes into it, and may register its own version where atm-bd supports registration. The registration points are the repository implementation override (REQ-ABD-0061) and the profile `validate` method that implementation owns (REQ-ABD-0063).

`atm-bd install` records a checksum for every file it writes. On a reinstall or upgrade it warns, by path, about each file changed locally, and keeps that file unless it is given `--overwrite`; it reports each registered override as an override (REQ-ABD-0092).

The intended loop is: the consumer patches its copy, files the patch upstream as an issue or pull request, and once a release carries the fix, the next `atm-bd install --overwrite` returns the file to the default.

Not consumer-replaceable: the main repo and its primary checkout (ADR-ABD-0001). atm-bd resolves them itself; no override selects another root or checkout.

### Rationale

Letting the consumer patch in place removes the wait for a release; warning on every install keeps each local patch visible until it is resolved; requiring `--overwrite` means an upgrade discards a patch only when the consumer chooses to; and filing the patch upstream makes the local change temporary rather than a permanent fork.

### Consequences

**Positive:**

- A consumer can fix an atm-bd problem in its own repository on the day it finds it.
- No local change is lost without an explicit `--overwrite`.
- Fixes found by consumers reach atm-bd as issues or pull requests and then reach every consumer.

**Negative:**

- A consumer that keeps a patch does not receive upstream changes to that file until it runs install with `--overwrite`.
- `--overwrite` replaces every locally changed file at once; a consumer that wants to keep one patch must reapply it.
- Install output grows by one warning per locally changed file on every run until the patch is resolved.

### Alternatives Considered

#### Alternative 1: Replace edited files on every install

**Description:**

Keep today's behaviour: replace a changed file and print that it was replaced.

**Pros:**

- Every repository always matches the release.

**Cons:**

- A consumer's fix is lost at the next upgrade.

**Why Rejected:**

Rand Lee: "Any local override/change w/ respect to the default must be warned when installing upgraded version"; and a replaced fix cannot be cleaned up on the next install once upstream fixes it, because it is already gone.

#### Alternative 2: Make installed files read-only to consumers

**Description:**

Allow changes only through registration points; treat any edited installed file as an error.

**Pros:**

- One source of truth per file.

**Cons:**

- A consumer cannot fix a file that has no registration point.

**Why Rejected:**

Rand Lee: consumers may "'change' or register their own version of things when possible"; consumers must be able to fix their own issues.

#### Alternative 3: Keep edited files silently

**Description:**

Skip changed files on install without a message.

**Pros:**

- No noise in install output.

**Cons:**

- A consumer never learns that its copy has diverged from the release.

**Why Rejected:**

Rand Lee: "any file that can be changed/overidden on consumer repo must at a minimum warn".