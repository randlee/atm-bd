# Decision: Each repo records the atm-bd versions it installed and is upgraded to the machine's atm-bd, per repo

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-03  
**Last Updated:** 2026-12-03  
**Owner:** Rand Lee  
**Decision Date:** 2026-12-03  

---

## ADR-ABD-0006: Each repo records the atm-bd versions it installed and is upgraded to the machine's atm-bd, per repo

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

Forces: Rand Lee ruled (Q28, 3 Dec 2026): "we should use semver for breaking changes", so a breaking change to the extension interface or to installed files is a new atm-bd major version. Every repo with atm-bd, hexide-bd or a future extension must be upgraded to the most recent version when the machine upgrades, per repo, not once per computer. atm-bd "could recommend running an upgrade on all repos (not as a subcommand, but could be coordinated w/ alpha-prime@hermes on this computer)"; "from a product standpoint, it is much trickier". Each team lands changes to its repo under its own PR rules. A user may have edited an installed file. Rand Lee also ruled (Q11) against artificial failures.

**Problem Statement:**

How does each repo learn that its installed atm-bd files are behind the machine's atm-bd, and how is it brought to the latest version, per repo, without a subcommand that touches every repo and without losing a user's edits?

### Decision

Each repo records what atm-bd installed in it in `.atm-bd/installed.toml` (proposed name): the atm-bd version and the version of each extension, rewritten whenever atm-bd writes installed files. `atm-bd start` compares the recorded atm-bd version with the machine's `atm_bd.__version__`: a lower recorded major version refuses with ErrorId ATM_BD_VERSION_MISMATCH and remedy `atm-bd upgrade`, the same error and remedy as ADR-ABD-0005; an atm-bd version behind within the same major prints a warning and runs; a record newer than the machine is open question 4. `atm-bd upgrade` (proposed name) upgrades the current repo to the machine's atm-bd and extensions, the latest on that machine, and backs up each installed file the user modified before replacing it. After a machine upgrade atm-bd recommends upgrading every repo; there is no all-repos subcommand. On Rand Lee's machines the fleet-wide run is coordinated with alpha-prime@hermes, which knows every repo on rand-m5 and rand-m4, and each team's lead upgrades its own repo and lands it under that team's PR rules.

### Rationale

A record in the repo is the only offline way to know what a repo was installed with, because the machine's atm-bd knows only its own version. Refusing on a lower recorded major version follows from semver: a breaking change to installed files means the repo's files may not work with the machine's atm-bd, and it matches the refusal of ADR-ABD-0005 so one error and one remedy cover both. Within a major version nothing breaking changed, so a warning reports the gap without an artificial failure (Q11). Upgrading per repo through each team's lead keeps every change under that repo's PR rules, as Rand Lee ruled out a subcommand that upgrades every repo.

### Consequences

**Positive:**

- Every repo can tell, offline, which atm-bd and extension versions it was installed with.
- A repo whose installed files are of a lower major version than the machine's atm-bd is refused at start, with the same error id and remedy as an extension outside its range.
- A user's edits to an installed file survive an upgrade as a backup.
- Each repo's upgrade lands under its own team's PR rules.

**Negative:**

- Each repo gains a tracked file that changes on every upgrade.
- A repo behind within the same major version only warns, and agents may ignore the warning.
- Upgrading every repo depends on alpha-prime@hermes and each team's lead; a user without alpha-prime has no fleet-wide path yet.
- A machine upgrade to a new major version blocks `atm-bd start` in every repo until that repo is upgraded.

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

#### Alternative 2: Upgrade once per computer

**Description:**

Upgrading the machine's atm-bd is the whole upgrade; repos keep the files they were installed with.

**Pros:**

- No per-repo step.

**Cons:**

- Each repo keeps installed files of an older version.

**Why Rejected:**

Rand Lee (Q28): every repo must be upgraded, per repo, not once per computer.

#### Alternative 3: No repo record; rely on the extension range check

**Description:**

Only `atm_bd.require()` (ADR-ABD-0005) checks versions.

**Pros:**

- No new file.

**Cons:**

- It compares an extension's floor with the machine's atm-bd and never sees a repo's installed files, so a repo left behind is not detected.

**Why Rejected:**

It cannot tell that a repo needs an upgrade, which the Q28 ruling requires.

#### Alternative 4: Refuse whenever the repo is behind

**Description:**

`atm-bd start` refuses on any version gap, not only a lower major version.

**Pros:**

- No repo runs behind the machine.

**Cons:**

- Every minor or patch atm-bd release blocks every repo until it is upgraded.

**Why Rejected:**

Within a major version nothing breaking changed, so refusing would be an artificial failure (Rand Lee, Q11).

### Implementation

Source: Rand Lee's Q28 ruling (3 Dec 2026, rulings-1120 entries 15:26 and 15:51): "we should use semver for breaking changes"; every repo with atm-bd, hexide-bd or a future extension must be upgraded to the most recent version when the machine's binaries or wheel upgrade, per repo, not once per computer; atm-bd could recommend upgrading all repos, not as a subcommand, coordinated with alpha-prime@hermes. The file name `.atm-bd/installed.toml` and the command name `atm-bd upgrade` are proposed names pending Rand Lee. Open product questions, not decided here: (1) how a user without alpha-prime@hermes finds and upgrades every repo on a machine; (2) how and when atm-bd shows the all-repos recommendation, since pip runs no atm-bd code after an upgrade; (3) what `atm-bd start` does in a repo with no installed record, such as one installed before this decision; (4) what it does when the record is newer than the machine's atm-bd; (5) whether `atm-bd start` also compares extension versions, and what it does when a recorded extension is not installed on the machine; (6) where a backup is written and how a modified installed file is detected; (7) whether `atm-bd upgrade` takes the machine's installed versions or first fetches the latest from PyPI.