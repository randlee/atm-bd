# atm-bd file re-organization plan (rev 3, after arch-hex reviews 1–51)

Source of truth: Rand's locked anchors in `docs/plans/atm-bd-shared-tool/anchors.json` (staging copy `~/.config/atm/share/atm-bd/role-anchors/anchors.json`, until A1 commits it).

- Each item names the anchors it satisfies, and nothing here adds behavior no anchor states.
- Retired anchors point to their replacements.
- Code facts are as of atm-bd origin/develop `873152e` (after #296 and #301) and hexide-bd origin/develop.

## Order (rev 3, Rand 15:55: unblock both teams with prereleases)

1. **A0 and A1**, as before.
2. **A2 (install layout), A6 (profile-bases) and A5 (repo override, including overridable start and verify) first.** They ship as atm-bd GitHub **prerelease P1**, through the prerelease process. Prereleases exist so hexide builds ahead; they are not a gate (ANC-148).
   - A5 reads `<profile>.toml` directly until A4 moves that file under sc-config.
   - This gives teams an escape hatch before anything else changes.
3. **hexide H1 starts against P1:** the `hexide-bd` base plus the `hexide-bd-lite` and `hexide-bd-swarm` profiles, and the formula move. The PyPI rename and the H1 records start right away; they don't need P1.
4. **A3, A4 and A7** go out as **prerelease P2**. A4 waits for sc-config.
5. **H1b:** moves hexide's roles and `[provider]` to the new locations, against P2.
6. **A8** merges once sc-compose ships drop-ins. No other item waits for it.
7. **The atm-bd release**, from main through sc-publish. Then hexide and fenix (F1) raise their atm-bd minimum to it.

External dependencies:
- **sc-compose:** the release that carries drop-ins and repo-over-package precedence ("phase y"). A8 raises atm-bd's sc-compose minimum to it; today it's `>=1.5.0` in `crates/atm-bd-types/pyproject.toml`, and `cli.py:618` mentions 1.9.0.
- **sc-config:** its Python binding (`sc-config-py`, in sc-runtime) as a new atm-bd dependency, for A4. atm-bd imports no sc_config today.
- **atm-core:** only for the open A7 point about which environment variables the daemon passes to hooks.

## Every item

- REQ and ADR records go first, made with the raptor template and passing judge-jev `quality`, citing anchor ids, and merged before the code PR (ANC-007, 015, 016).
- Beads are created by the lead, and arch-hex reviews them.
- The planning gate runs on the beads.
- Dev, then QA. QA runs the plan-anchor development gate on the PR, any failing cell is a blocking finding, and the run id goes in the QA PASS.
- arch-hex reviews the implementation.
- arch-ai approves the full sha. arch-ai checks the gate run id at that point; QA's PASS is its single source.

## atm-bd (ab-lead)

### A0. Records and gate questions (before any code QA)

- REQ/ADR records for A2–A8 (ANC-007, 015, 016).
- Development-gate questions generated and tuned for every anchor A1–A8 cite, by the plan-anchoring tuner. Today 0 of the locked anchors have dev questions, so the gate would pass without checking anything.

DONE:
- The records are merged, and judge-jev `quality` passes for each.
- `anchors.json` has frozen dev questions and fixtures for each cited anchor.
- The fixture check passes.

### A1. Skill and references (docs only; abd-x0h7)

- `.claude/skills/atm-bd-profile-authoring/SKILL.md`.
- One reference file per file type, each citing its anchors: `references/role.md`, `formulas.md`, `task-templates.md`, `skills-and-subagents.md`, `references.md`, `scripts.md`, `settings.md`, `profile-bases.md`, `quality-policy.md`.
- The anchors files and `anchor-tuning/`.
- REQ-ABD-0046's copy statement and REQ-ABD-0058 are marked superseded.
- The QA template gets the development-gate step.

DONE: merged; every reference cites only locked anchors; the QA template step runs against one sample PR.

### A8. sc-compose drop-in (abd-734t; merge waits for sc-compose's release)

- `atm-bd install` and upgrade write `atm-bd.toml`, plus one drop-in per installed profile, registering the packages' template and formula folders (ANC-137, 139).
- Repo copies are unchanged until sc-compose's drop-ins have been tested after its release (ANC-140).
- The repo-over-package precedence (ANC-138) is sc-compose's behavior. A8's test proves it through `atm-bd install` plus a render.
- `atm task assign` templates stay in the repo, because ATM doesn't read sc-compose drop-ins (ANC-123).

DONE:
- A scratch-repo install shows the drop-in files.
- sc-compose renders a template from the package with no repo copy.
- A same-name repo template renders instead of the package one.
- The sc-compose minimum is raised.

### A2. Install layout (`plugins.py` install, `registry()`, users of `HARNESS_DIRS`)

- **Roles:** one copy, at `.atm-bd/<profile>/roles/<file>` or, when shared, `.atm-bd/<profile-base>/roles/<file>`, and none in the harness `roles/` folders (ANC-146, 025).
- **Formulas, templates and references:** one set under `.atm-bd/<profile>/` or `.atm-bd/<profile-base>/`, committed (ANC-121, 124, 056, 065, 079, 025).
- **`SKILL.md` and agent files:** one copy per harness folder (ANC-075, 076). They name templates by a path from the repo root (ANC-122, 123).
- **Checksums:** recorded for every file install writes (ANC-057).
- **Edited files:** on reinstall or upgrade, print a warning naming the file and keep it; replace it only with `--force` (ANC-106, 107, 126). This replaces today's "was edited locally; replaced" behavior, including its stale hint (`plugins.py:575-589`).
- **Never written:** `*.local.*` files (ANC-125) and `quality-policy.md` (ANC-127).
- **Missing quality policy:** if a quality-mgr repo has no `quality-policy.md`, print a warning naming it (ANC-128).
- **Migration:** upgrade deletes an old per-harness copy only if its sha256 matches the manifest. For an edited copy it prints the ANC-106 warning and deletes it only with `--force`. It lists every copy it deleted.

DONE, one check per anchor, in a scratch repo:
- `git ls-files` shows the layout (146, 121, 124, 056, 065, 079).
- Each harness folder has its `SKILL.md` and agent files (075, 076), and the template paths they name resolve from the repo root (122, 123).
- The manifest has a checksum for every written file (057).
- An edited file → warning, file kept; `--force` → replaced (106, 107, 126).
- A pre-existing `.local.` file and `quality-policy.md` are byte-identical after install (125, 127).
- A missing `quality-policy.md` → warning (128).
- An edited old copy survives the migration without `--force`.

### A3. `atm-bd instructions` (`instructions.py`, `role_files` at `plugins.py:127`)

- **Where role text comes from:**
  - `.atm-bd/<profile>/roles/` for each phase in progress, then `.atm-bd/<base>/roles/` for that profile's base (ANC-146).
  - `.atm/roles/<role>.md` always.
  - `.atm/roles/<profile>/<role>.md` only while a phase of that profile is in progress.
  - It works with no profile installed.
  - The role comes from the ATM roster, as today (ANC-019, 061, 064, 066).
- **How it's printed:** every line names its profile, a file shared by several phases is printed once, and the output is the same for every harness (ANC-021, 062, 063).

DONE: one test per anchor (019, 021, 061, 062, 063 across claude, codex and cursor, 064, 066, 146), in a scratch repo with two phases in progress. Includes: a role shared through a base prints once, labeled with the profile in use (146, 021).

### A4. Settings (needs sc-config; `phase.py`, `_merge_policy` at `plugins.py:32-40`)

- **Committed:** phase files (ANC-129) and `installed.toml` (ANC-130).
- **Per machine and outside Git:** G7 uses per-version environments under `~/.local/share/atm-bd/venvs/`; it supersedes `.atm-bd/python` and ANC-135 (Rand approval, arch-ai message `01M9SE6VS02M9Z3TGGH8YSZVDX`).
- **`[provider]`:** moves from phase files to `.atm-bd/shared.toml` (ANC-085). That file is from the repo design `docs/atm-bd/design/startup-and-install.md:20`. It is one atm-bd file per repo, not a per-profile file, so it fits ANC-009.
- **Profile definition settings:** package defaults that a repo overrides in `.atm-bd/<profile>/<profile>.toml`, plus `.atm-bd/<profile>/<profile>.local.toml` for one user. Resolved through sc-config (ANC-131). Remove `_merge_policy` (ANC-091).
- **Team settings:** read from `.atm.toml` and the ATM roster, never stored by atm-bd (ANC-132).
- **`ATM_IDENTITY`, `ATM_TEAM`, task scratch and worktree paths:** environment only (ANC-133).
- **Cron schedule:** a setting with a global default (ANC-134). Today it's hard-coded at `profile.py:83` and `atm_bd_lite/__init__.py:51`.
- **Timeouts:** settings with global defaults (ANC-141). The defaults keep today's values; no default is lowered (ANC-147). Today's sites: `atm_bd/__init__.py:7-8` (`COMMAND_TIMEOUT_SECONDS` 2.5, start/stop 30), used at `atm.py:30`, `:63` and `cli.py:110`, `:119`; `cron_collect.py:23` (`_command` default 8); `repo_config.py:17` (`Bd` timeout 8); and the hook scripts' `timeout=1` (atm-bd-task-hook-impl).
- **Upgrade output:** every repo override and every `.local` override (ANC-092, 105).

DONE:
- Phase files and `installed.toml` are tracked, and `.atm-bd/python` is ignored (129, 130, 135).
- No file atm-bd writes contains team, identity or task-path values (132, 133).
- `[provider]` is read from `shared.toml`, and a phase file without it works (085).
- A repo override, a `.local` override, a changed cron schedule and a changed timeout each resolve with provenance and show in the upgrade output (131, 134, 141, 092, 105).

### A5. Repo implementation override (needs abd-ho4y, shipped in 0.25.15/0.25.16; reads `<profile>.toml` directly until A4; `plugins.resolve` at `plugins.py:154`)

- `implementation = "<module>:<Class>"` in `.atm-bd/<profile>/<profile>.toml` wins over the entry point.
- The module may be committed under `.atm-bd/<profile>/`.
- Upgrade reports it as an override (ANC-093, 094, 095).
- **Start and verify run through the profile class** (ANC-004, 006, 093):
  - The plan read and plan checks in `_preflight` move into `CoreProfile.validate`, which already exists and which lite's override calls through `super()`. There's no new method, so nothing collides with `atm_bd/plan_checks.py`.
  - The plan read uses the shared bd module from abd-ho4y (ANC-143, 144, 145).

DONE:
- In a scratch repo, a committed subclass that overrides `start` and `validate` is the class constructed.
- `atm-bd start` and `atm-bd verify` both use the override, so it can replace the plan read.
- Lite's `validate` override still runs core checks through `super()`.
- The upgrade output names the override.

### A6. Profile-bases

- Declared with `base = "<base>"` in `profile.toml` (ANC-116). A base is files only, with no class.
- Written to `.atm-bd/<base>/`, one copy, on both install and upgrade (ANC-054, 058, 059, 117).
- **Roles shared by the profiles live in the base:** `.atm-bd/<base>/roles/` (ANC-025: the path names the profile-base). A3's `atm-bd instructions` reads a profile's own roles first, then its base's roles, labeled with the profile in use (arch-ai, arch-hex finding 36).
- Profiles that share a base upgrade together; upgrading one alone either upgrades all of them or is refused (ANC-118).
- A repo may have one or several of them installed (ANC-119).
- Lint reports a file that's in both the base and a profile, or in two profiles (ANC-055).
- **No uninstall command** (at Rand's direction). ANC-120 stays locked but deferred: it isn't exercised until an uninstall command exists, and the gate doesn't count it as covered.

DONE, with a fixture package of one base and two profiles:
- `base =` in `profile.toml` is what declares the base (116).
- Installing one profile also installs its base (058), into `.atm-bd/<base>/` and not `.atm-bd/<profile>/` (054).
- A repo with only one of the profiles installed is valid (119).
- Install one, then both: one base copy (059).
- Upgrading rewrites the base files (117).
- Upgrading one alone either upgrades both or is refused (118).
- A conflicting file is reported by lint (055).

### A7. Hooks and cron (`profile.py:21` `TASK_HOOKS`, `:77`, `:83`; `atm_bd_lite/__init__.py:12` `HOOK_SCRIPTS`, `:49`, `:51`)

- **atm-bd-lite:** replace the repo `*-impl.py` copies, and the bootstrap's version check against `SKILL.md`, with wrappers that run package code, as hexide does. A repo can still override through A5.
- **One hook list:** `profile.toml [hooks]`. Remove `HOOK_SCRIPTS` and the hard-coded script path and cron entries at the four sites above.
- **Where the wrappers live:** `.atm-bd/<profile>/scripts/`, not a harness folder (ANC-025 style).
- **Kept as they are:** each hook or cron function returns ATM commands (ANC-001), a hook checks that its phase runs its profile (ANC-003), the close hook is at most 150 lines (ANC-005), and the cron at most 100 (ANC-008).
- **bd access:** the moved code keeps using `atm_bd/bd.py`, and `test_bd_scope.py` stays green (ANC-143, 145).
- **Settings read on every call:** each hook and cron call reads the phase file, `.atm.toml` and settings when it runs (ANC-078).
- **Open, needs atm-core:** which environment variables the daemon passes to a hook.

DONE:
- A phase start on a scratch repo registers package-code wrappers.
- A settings change takes effect on the next call.
- A test shows a hook refusing a phase that runs another profile (003).
- Line counts are within limits (005, 008).

## hexide-bd (hex-lead), against prereleases P1/P2 (ANC-148)

### H1. Adopt a profile-base, with both profiles (needs prerelease P1: A2 and A6; the role and [provider] moves are H1b, needing P2)

- **Today:** hexide-bd has one plugin folder, `plugins/hexide-bd`, with profile `hexide-bd-lite` and formulas in `plugins/hexide-bd/formulas/`.
- **Target (ANC-142, Rand 10:45):**
  - Shared files stay where they are and become the base `hexide-bd`.
  - Two separately installable profiles:
    - `plugins/hexide-bd-lite`, with `base = "hexide-bd"`;
    - `plugins/hexide-bd-swarm`, with `base = "hexide-bd"`.
  - Each profile folder holds its registry info.
- **No new swarm code in H1** (Rand 10:51).
  - Today no file has "swarm" in its path. Swarm appears only as the `--swarm` mode of the shared `hexide-bd-planning` skill (`plugins/hexide-bd/README.md`, `.claude-plugin/plugin.json`).
  - So `plugins/hexide-bd-swarm` owns only its registry info: `profile.toml` (with `base = "hexide-bd"`) and `roles.toml`. Everything else is base.
  - Its entry point names the same class hexide-bd-lite uses (hexide's `PhaseProfile`, an empty `CoreProfile` subclass), so there's no new class.
  - Swarm behavior is separate work.
- **Names:**
  - The PyPI package is renamed `hexide-bd` (Rand 10:45).
  - The profiles keep their own names, so there's no profile called `hexide-bd` and the base folder `.atm-bd/hexide-bd/` is unambiguous.
- **Installed formulas** move from `.claude/skills/hexide-bd-lite/formulas` to the base and profile layout (hxd-fzk7).
- **The atm-bd minimum** is raised.

DONE:
- A scratch repo upgraded from the `hexide-bd-lite` 0.1.10 package to the renamed `hexide-bd` package gives the A2/A6 tree.
- `atm-bd install hexide-bd-lite`, then `hexide-bd-swarm`, leaves one base copy and lint reports 0 conflicts.
- Each profile installs alone, and each resolves through `registry()`.
- A lite phase runs. Swarm is required to be installable, not runnable (ANC-142), so there's no swarm phase run.
- ANC-116, 117 and 118 are proved by A6's fixture, not by H1.
- After the upgrade, only one installed package provides each profile name: the old `hexide-bd-lite` package is removed, or the registry refuses duplicate names (`plugins.py:170`).

## fenix / atm-bd-orchestration, after the atm-bd release

### F1. Adopt the layout and settings (needs A2, A3, A4)

- Roles, formulas, templates and references move to `.atm-bd/atm-bd-orchestration/`.
- `[provider]` moves to `.atm-bd/shared.toml`.
- Overrides go through `<profile>.toml`.
- The profile keeps its own class.

DONE: an orchestration phase starts, and `atm-bd instructions` prints its roles from the new location.

## Settled

- **`plan-export` stays** (Rand 15:21). The console and verify read its output (`plan_checks.py:168`, `cli.py:152`), and ANC-011 requires the console to work.
- **QA runs the development gate** (Rand 15:21). It ships in A0 and A1.
