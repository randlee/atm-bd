# Profile installation and first release decisions

Status: Rand's 13:58 PT review of `abd-27g`, 9 December 2026. This is a
reviewable design; implementation and record changes follow approval.
The compiler report is tracked separately as `abd-tg4`.

## Profile home and upgrades

`$ATM_HOME/.atm-bd/profiles/<profile>/` exists to test unreleased atm-bd and
profile builds before release. If `ATM_HOME` is unset, use the user's home:
`~/.atm-bd/profiles/<profile>/`. The selected installed profile home holds
one authoritative set of its `profile.toml`, templates, policy, role manifest
and role files. Do not make separate `user/` and `dist/` copies of those files:
that creates a second source, conflicting with REQ-ABD-0046. Selection between
a release and an unreleased build must identify one profile source explicitly.

Repository-specific configuration is user-editable under
`.atm-bd/<profile>/<config>`; configuration shared by all profiles, such as
the repo URL, is user-editable in `.atm-bd/shared.toml` (or `.yml`). It is
sc-config compatible and resolves through sc-config's built-in seven-layer
override, without custom layering. Profile distribution assets, installed
skills, role directives and installer metadata are installer-managed; users do
not edit them. Do not move harness skill destinations.

Install and upgrade support `--dry-run` and `--overwrite`. Preserve user
configuration on upgrade. Back up every file replaced, and refuse to overwrite
files atm-bd did not install unless `--overwrite` is given. A dry run makes no installation changes and shows creates, preserved files,
replacements and conflicts; its required HTML report is the only
output file it writes;
`--dry-run --overwrite` previews an overwrite. Existing repos on rand-m5 get a
one-time manual cleanup and fresh install; do not build old-lock migration.

## Quality-manager guidance and plan location

Keep the names `quality-mgr.md` and `quality-mgr.<profile>.md`. `qa` is the
roster role; atm-bd maps it to the base quality-manager directive and the
active profile's quality-manager directive. The base prompt uses the running
harness's folder, for example:

```text
Read .<harness>/agents/quality-mgr.md for your directive
```

Here `<harness>` is the actual running harness, such as `claude` or `codex`.
The base directive does not prescribe a plan location or storage format. It
points quality-mgr to the active profile's guidance. Lite plans use a planning
workflow very similar to orchestration, and quality-mgr operates the same way
in both. Lite's phase configuration identifies the phase root bead; its skill
says the phase repo owns the pour template. Orchestration guidance identifies
the plan as the beads under the root. Profile guidance explains how to locate
the applicable plan in context, rather than inferring it from `profile.toml`.
Use the existing `roles.toml` `qa` registration to locate the guidance; no new
manifest field is proposed. If the applicable guidance cannot identify the
plan, report that and ask the task owner rather than guessing.

## First stable release and packaging

Pursue hexide-bd (likely closer to release) and atm-bd-orchestration
aggressively in parallel. Defer atm-bd-lite in favor of hexide-bd-lite and
atm-bd-orchestration. Orchestration must reach parity with its current release,
and must be simplified to become stable and reliable. A stable atm-bd release
installed globally with `uv tool` is the critical path. From its first release,
atm-bd-orchestration installs through the atm-bd installer. Retire its separate
installer and sc-install hook, and update the synaptic-canvas registry entry.
No script installs global session hooks.

atm-bd owns the `atm-bd` distribution name. The orchestration profile is a
satellite in the `atm-bd-orchestration` wheel; its console also ships in that
wheel, never the `atm-bd` wheel. atm-bd may build that wheel only by referencing
the orchestration repository. No orchestration-specific asset moves into the
atm-bd repo unless atm-bd-lite needs it as a shared resource.

Release steps:

1. Coordinate distribution ownership and the console's transition with Fenix;
   prepare the satellite wheel and its discoverable profile entry point from
   the orchestration repo.
2. Complete and test the install, coexistence and phase-hook decisions below;
   reach orchestration parity while simplifying its implementation. Validate
   fresh installs after the one-time manual cleanup and preserve user config.
3. Build and verify stable artifacts, release preflight and CI for atm-bd and
   the satellite, then publish the framework and orchestration distributions
   with their assigned names. The current framework release manifest has PyPI
   publication disabled; enabling it is release work, not this document.
4. Retire the old installer and integration, update the registry and publish
   the release and user upgrade instructions together.

After publication, the intended installation is:

```sh
uv tool install atm-bd
uv tool inject atm-bd atm-bd-orchestration
atm-bd install atm-bd-orchestration --repo <repo>
```

The satellite must be present in the same tool environment for entry-point
profile discovery. Verify these commands against the released artifacts. For
upgrades, update the tool and satellite, then use the supported atm-bd upgrade
flow and ownership rules; its exact CLI spelling remains implementation work.

## Installation and coexistence

- No install-time content templating. Repo values come from sc-config at
  runtime; the rendered `atm-bd-orchestration.yaml` goes away.
- Before writes, preflight `atm`, `bd` and `sc-compose` on PATH.
- Copy common files, then per-harness override files. A profile declares its
  harness-specific file sets; preserve Claude-only agent placement.
- Install adds no ATM members by default. A profile may add them through an
  atm-bd-defined process. Orchestration uses it for its notification identity
  and dev-sanity. Check every proposed name for host-wide uniqueness, as Herdr
  requires, before adding it.
- The profile's phase hook owns launchers and task-hook and cron registration.
- Profiles must coexist: tests must prove profiles do not intersect or overwrite
  each other. A destination collision is a failure, not a warning.

### Current orchestration rendering and `--rust`

As background, Fenix verified the orchestration develop installer. It currently renders the
configuration from `registry.yaml`, and separately substitutes seven variables
in 44 shipped files: three agents, five docs, 31 example vars JSON files and
five test files. The target removes both kinds of install-time rendering:
agents and docs read repo values from sc-config at runtime, while examples and
tests use fixed sample values. Existing agent-existence checks become runtime
or preflight checks. The old lite-copy check is dropped with manual cleanup.

There is no `--rust` option in the current orchestration installer. Rust is a
file-set choice, not content templating: atm-bd already supports language
selection using `roles.toml` `languages` and language packages. If orchestration
adopts `--rust`, it uses that mechanism. Hexide-bd is Rust-only. Harness
variation is also a file-set choice: orchestration currently puts agents in
Claude and skills in Claude, Codex and Cursor, with no Codex-specific content.

## Compiler and install reports

`abd-tg4` owns implementation; the install report is required before the first
release. Both `atm-bd install` and `atm-bd install --dry-run` generate an HTML
report file as part of the install package itself. The report, rather than a
static inventory, is the answer to what an installation produces.

The report presents an expandable tree of every destination file, including
the global profile home, `.claude`, `.codex`, `.cursor`, `.beads`, `.atm-bd`,
and any other destination. Each file has columns for its source repository,
source path, how it was produced (copied, rendered from a `.j2`, or selected
by a flag such as `--rust` or a language), and conflict status. Reporting a
rendered source does not authorize install-time content rendering, which is
ruled out above.

List as conflicts every destination where two sources or profiles would land
different content, and every file atm-bd would refuse to overwrite. Running all
profiles into one empty directory gives the cross-profile conflict view; a
collision fails the coexistence check. The report must let Rand spot an
incorrect install at a glance. `atm-bd compile atm-bd-orchestration` must also
run without errors.

## Shared GitHub and QA reports

atm-bd defines default sc-compose templates for a GitHub issue and a GitHub
comment; all consumers share them. Each template ends with the rendered
signature `-- <ATM_IDENTITY>@<ATM_TEAM>` using the current values.

Every profile must ship QA report templates. Quality-manager reports are
rendered from the active profile's templates, never hand-written. Each template
renders the same signature footer. If identity or team is missing, report the
missing value rather than inventing a signature.
