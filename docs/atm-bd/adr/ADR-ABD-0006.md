# Decision: Each repo records the atm-bd versions it installed, atm-bd start blocks a repo behind the machine, and the release process coordinates upgrading every repo

**Status:** Superseded  
**Version:** 0.3.1  
**Created:** 2026-12-03  
**Last Updated:** 2026-12-05  
**Owner:** Rand Lee  
**Decision Date:** 2026-12-03  

---

## ADR-ABD-0006: Each repo records the atm-bd versions it installed, atm-bd start blocks a repo behind the machine, and the release process coordinates upgrading every repo

**Status:** Superseded  

Superseded by G7, including G7-4 removal of the installed-record start gate. Rand approved 2026-12-13 20:50 PT; arch-ai message `01M9SE6VS02M9Z3TGGH8YSZVDX`.

### Related Documents

**Requirements:**

- REQ-ABD-0024
- REQ-ABD-0025
- REQ-ABD-0026
- REQ-ABD-0073

**Architecture Decisions:**

- ADR-ABD-0002

### Context

atm-bd and its extensions write skill, hook and cron files into each repo that uses them, but atm-bd itself is installed once per computer. When the computer's atm-bd upgrades, every repo still holds the files of the version it was installed with, and nothing tells an agent that its repo is behind.

**Background:**

Forces: Rand Lee ruled (Q28, 3 Dec 2026, 15:26): "we should use semver for breaking changes", so a breaking change to the extension interface or to installed files is a new atm-bd major version. Every repo with atm-bd, hexide-bd or a future extension must be brought to the most recent version when the machine upgrades, per repo, not once per computer, and not by a subcommand that upgrades every repo (15:51). Rand Lee ruled at 16:10 that notifying alpha-prime@hermes is part of the release process, not the product, and that atm-bd start blocks on any out-of-date version, with an --override flag; he also ruled (Q30) that agents ignore warnings. Each team lands changes to its repo under its own PR rules. Edited installed files are warned about and kept unless `--force` is used; REQ-ABD-0073 owns that behavior.

**Problem Statement:**

How does each repo learn that its installed atm-bd files are behind the machine's atm-bd, how is it stopped from running behind, and how is every repo brought to the latest version, per repo, without a subcommand that touches every repo?

### Decision

Each repo records what atm-bd installed in it in `.atm-bd/installed.toml`: the atm-bd version and the version of each extension, rewritten whenever atm-bd writes installed files. `atm-bd start` compares the recorded atm-bd version with the machine's `atm_bd.__version__` and refuses when the recorded version is lower, of any size of gap, with ErrorId ATM_BD_VERSION_MISMATCH and remedy `atm-bd install`; `atm-bd start --override` skips this check and runs anyway. A repo with no installed record, such as one installed before this decision, counts as out of date: `atm-bd start` refuses it with the same error and remedy, `atm-bd install` installs the repo's files and writes the record, and `--override` still skips the check. A record newer than the machine is open question 2. `atm-bd install` installs the current machine's atm-bd and extension files into the current repo, refreshing unedited installed files. For an edited installed file, it warns and keeps the file unless `--force` is used, as detailed in REQ-ABD-0073. Upgrading every repo is a release-process step, not product code: atm-bd itself shows no all-repos recommendation. When a new atm-bd or hexide-bd is published, and Rand Lee approves, alpha-prime@hermes is told to coordinate upgrading all repos and to notify each repo's lead over ATM; each lead installs into their own repo and lands it under that team's PR rules. For a breaking change nothing is announced until hexide-bd is also published. Because start blocks on any lower version, whether atm-bd 0.x minor releases count as breaking under semver does not change behaviour, and no extra rule is added for 0.x.

### Rationale

A record in the repo is the only offline way to know what a repo was installed with, because the machine's atm-bd knows only its own version. Blocking on any lower version with ErrorId ATM_BD_VERSION_MISMATCH and the install remedy makes a repo left behind stop at its next start instead of running with a warning that agents ignore (Rand Lee, Q30); `--override` leaves a deliberate way through. Keeping the all-repos notification in the release process lets Rand Lee gate it, hold a breaking change until hexide-bd is published, and reach every repo through alpha-prime@hermes, which knows where every repo is, while each lead keeps the change under that repo's PR rules.

### Consequences

**Positive:**

- Every repo can tell, offline, which atm-bd and extension versions it was installed with.
- A repo whose installed files are behind the machine's atm-bd is stopped at start with the same error id and remedy as an extension outside its range.
- `atm-bd install` refreshes unedited installed files; edited installed files are kept unless `--force` is used, as detailed in REQ-ABD-0073.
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

Only a per-extension runtime range check checks versions.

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

Source: Rand Lee's Q28 rulings (3 Dec 2026, rulings-1120 entries 15:26, 15:51 and 16:10): "we should use semver for breaking changes"; every repo with atm-bd, hexide-bd or a future extension must be brought to the most recent version when the machine's binaries or wheel upgrade, per repo, not once per computer; notifying alpha-prime@hermes is part of the release process, not the product; atm-bd start blocks on any out-of-date version, with an --override flag. Rand Lee's later clarification for PR #91 is that the remedy is `atm-bd install`; unedited installed files are refreshed, with no separate upgrade subcommand or backup behavior. Edited installed file behavior is owned by REQ-ABD-0073. The file `.atm-bd/installed.toml` and the `--override` flag remain approved. Rand Lee's rule as given by arch-ai (3 Dec 2026, 17:05): a repo with no `.atm-bd/installed.toml` makes atm-bd start refuse with ATM_BD_VERSION_MISMATCH and remedy `atm-bd install`, which writes the record; `--override` still skips the check. Open product questions, not decided here: (1) how a user without alpha-prime@hermes finds every repo on a machine; (2) what `atm-bd start` does when the installed record is newer than the machine's atm-bd, of a higher major or a higher version within the same major; (3) whether `atm-bd start` also compares extension versions, and what it does when a recorded extension is not installed on the machine.
