# Decision: Each repo records the atm-bd versions it installed, atm-bd start blocks a repo behind the machine, and the release process coordinates upgrading every repo

**Status:** Draft  
**Version:** 0.3.0  
**Created:** 2026-12-03  
**Last Updated:** 2026-12-03  
**Owner:** Rand Lee  
**Decision Date:** 2026-12-03  

---

## ADR-ABD-0006: Each repo records the atm-bd versions it installed, atm-bd start blocks a repo behind the machine, and the release process coordinates upgrading every repo

**Status:** Draft  

### Related Documents

**Requirements:**

- REQ-ABD-0024
- REQ-ABD-0025
- REQ-ABD-0026
- REQ-ABD-0021
- REQ-ABD-0023

**Architecture Decisions:**

- ADR-ABD-0002
- ADR-ABD-0005

### Context

atm-bd and its extensions write skill, hook and cron files into each repo that uses them, but atm-bd itself is installed once per computer. When the computer's atm-bd upgrades, every repo still holds the files of the version it was installed with, and nothing tells an agent that its repo is behind.

**Background:**

Forces: Rand Lee ruled (Q28, 3 Dec 2026, 15:26): "we should use semver for breaking changes", so a breaking change to the extension interface or to installed files is a new atm-bd major version. Every repo with atm-bd, hexide-bd or a future extension must be upgraded to the most recent version when the machine upgrades, per repo, not once per computer, and not by a subcommand that upgrades every repo (15:51). Rand Lee ruled at 16:10 that notifying alpha-prime@hermes is part of the release process, not the product, and that atm-bd start blocks on any out-of-date version, with an --override flag; he also ruled (Q30) that agents ignore warnings. Each team lands changes to its repo under its own PR rules. A user may have edited an installed file.

**Problem Statement:**

How does each repo learn that its installed atm-bd files are behind the machine's atm-bd, how is it stopped from running behind, and how is every repo brought to the latest version, per repo, without a subcommand that touches every repo and without losing a user's edits?

### Decision

Each repo records what atm-bd installed in it in `.atm-bd/installed.toml`: the atm-bd version and the version of each extension, rewritten whenever atm-bd writes installed files. `atm-bd start` compares the recorded atm-bd version with the machine's `atm_bd.__version__` and refuses when the recorded version is lower, of any size of gap, with ErrorId ATM_BD_VERSION_MISMATCH and remedy `atm-bd upgrade`, the same error and remedy as ADR-ABD-0005; `atm-bd start --override` skips this check and runs anyway. A repo with no installed record, such as one installed before this decision, counts as out of date: `atm-bd start` refuses it with the same error and remedy, `atm-bd upgrade` writes the record, and `--override` still skips the check. A record newer than the machine is open question 2. `atm-bd upgrade` upgrades the current repo to the machine's atm-bd and extensions, the latest on that machine, and backs up each installed file the user modified before replacing it. Upgrading every repo is a release-process step, not product code: atm-bd itself shows no all-repos recommendation. When a new atm-bd or hexide-bd is published, and Rand Lee approves, alpha-prime@hermes is told to coordinate upgrading all repos and to notify each repo's lead over ATM; each lead upgrades its own repo and lands it under that team's PR rules. For a breaking change nothing is announced until hexide-bd is also published. Because start blocks on any lower version, whether atm-bd 0.x minor releases count as breaking under semver does not change behaviour, and no extra rule is added for 0.x.

### Rationale

A record in the repo is the only offline way to know what a repo was installed with, because the machine's atm-bd knows only its own version. Blocking on any lower version, with the same error and remedy as ADR-ABD-0005, makes a repo left behind stop at its next start instead of running with a warning that agents ignore (Rand Lee, Q30); `--override` leaves a deliberate way through. Keeping the all-repos notification in the release process lets Rand Lee gate it, hold a breaking change until hexide-bd is published, and reach every repo through alpha-prime@hermes, which knows where every repo is, while each lead keeps the change under that repo's PR rules.

### Consequences

**Positive:**

- Every repo can tell, offline, which atm-bd and extension versions it was installed with.
- A repo whose installed files are behind the machine's atm-bd is stopped at start with the same error id and remedy as an extension outside its range.
- A user's edits to an installed file survive an upgrade as a backup.
- Every repo is told to upgrade through one gated release step, and each repo's upgrade lands under its own team's PR rules.

**Negative:**

- Each repo gains a tracked file that changes on every upgrade.
- Every atm-bd release, even a patch, blocks `atm-bd start` in each repo until that repo is upgraded or started with `--override`.
- Upgrading every repo depends on the release process, alpha-prime@hermes and each team's lead; a user without alpha-prime has no fleet-wide path yet.
- An agent can use `--override` to keep running behind.

### Alternatives Considered

#### Alternative 1: An all-repos upgrade subcommand

**Description:**

One atm-bd command finds and upgrades every repo on the machine.

**Pros:**

- One command after a machine upgrade.

**Cons:**

- atm-bd must know where every repo is, and the command changes repos outside their teams' PR rules.

**Why Rejected:**

Rand Lee (Q28, 15:51): recommend an upgrade on all repos "not as a subcommand".

#### Alternative 2: atm-bd shows an all-repos recommendation

**Description:**

After a machine upgrade, atm-bd itself tells the user to upgrade every repo.

**Pros:**

- No release step is needed.

**Cons:**

- pip runs no atm-bd code after an upgrade, and atm-bd does not know where every repo is.

**Why Rejected:**

Rand Lee (Q28, 16:10): notifying alpha-prime@hermes is part of the release process, not the product.

#### Alternative 3: Upgrade once per computer

**Description:**

Upgrading the machine's atm-bd is the whole upgrade; repos keep the files they were installed with.

**Pros:**

- No per-repo step.

**Cons:**

- Each repo keeps installed files of an older version.

**Why Rejected:**

Rand Lee (Q28): every repo must be upgraded, per repo, not once per computer.

#### Alternative 4: No repo record; rely on the extension range check

**Description:**

Only `atm_bd.require()` (ADR-ABD-0005) checks versions.

**Pros:**

- No new file.

**Cons:**

- It compares an extension's floor with the machine's atm-bd and never sees a repo's installed files, so a repo left behind is not detected.

**Why Rejected:**

It cannot tell that a repo needs an upgrade, which the Q28 ruling requires.

#### Alternative 5: Warn and run within a major version

**Description:**

`atm-bd start` refuses only a lower major version and prints a warning for a lower version within the same major (ADR-ABD-0006 version 0.1.0).

**Pros:**

- A minor or patch release blocks no repo.

**Cons:**

- A repo behind within a major runs on, and the warning is ignored.

**Why Rejected:**

Rand Lee (Q30): "agents simply ignore warnings"; (Q28, 16:10): atm-bd start blocks on any out-of-date version.

### Implementation

Source: Rand Lee's Q28 rulings (3 Dec 2026, rulings-1120 entries 15:26, 15:51 and 16:10): "we should use semver for breaking changes"; every repo with atm-bd, hexide-bd or a future extension must be upgraded to the most recent version when the machine's binaries or wheel upgrade, per repo, not once per computer; notifying alpha-prime@hermes is part of the release process, not the product; atm-bd start blocks on any out-of-date version, with an --override flag. The file `.atm-bd/installed.toml`, the command `atm-bd upgrade`, the `--override` flag and the backups are approved by Rand Lee (16:10). Rand Lee's rule as given by arch-ai (3 Dec 2026, 17:05): a repo with no `.atm-bd/installed.toml` makes atm-bd start refuse with ATM_BD_VERSION_MISMATCH and remedy `atm-bd upgrade`, which writes the record; `--override` still skips the check. Open product questions, not decided here: (1) how a user without alpha-prime@hermes finds and upgrades every repo on a machine; (2) what `atm-bd start` does when the installed record is newer than the machine's atm-bd, of a higher major or a higher version within the same major; (3) whether `atm-bd start` also compares extension versions, and what it does when a recorded extension is not installed on the machine; (4) where a backup is written and how a modified installed file is detected; (5) whether `atm-bd upgrade` takes the machine's installed versions or first fetches the latest from PyPI.