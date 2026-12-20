# atm-bd

atm-bd website: https://randlee.github.io/atm-bd/

atm-bd is infrastructure for building **profiles**: packaged ways to run AI
agent teams through planned work. A profile defines the process, roles,
formulas, templates and hooks for a team. [Beads](https://github.com/gastownhall/beads)
keeps the work record; [ATM](https://github.com/randlee/atm-core) supplies the
messaging and task layer.

The framework provides shared types, profile installation, hook and cron
integration, and a compiler and report for checking a profile. Profiles can
build their own process on those pieces instead of rebuilding the plumbing.

## Architecture

```mermaid
flowchart TB
    P[Profile: roles, formulas, templates, hooks and cron]
    F[atm-bd framework: contracts, installation, shared cron and compiler]
    B[Beads: work record]
    A[ATM: tasks, messages, hooks and cron]
    P -->|uses| F
    P -->|plans work| B
    F -->|reads and updates work| B
    F -->|registers and dispatches| A
```

A profile depends on the framework's interfaces; the shared contracts do not
require a particular profile's process. The Python distribution also bundles
the lite reference profile. Other installed profiles are discovered through
Python entry points. See the [profile interface](https://github.com/randlee/atm-bd/blob/develop/crates/atm-bd-types/src/plugin.rs)
and [profile discovery](https://github.com/randlee/atm-bd/blob/develop/python/atm_bd/plugins.py).

## Framework capabilities

### Planning

Profiles can describe planned work as [sc-compose](https://github.com/randlee/sc-compose)
formulas and pour it into Beads. The lite profile's
[workflow graph](https://github.com/randlee/atm-bd/blob/develop/python/atm_bd_lite/assets/skills/atm-bd-lite/GRAPH.md) shows one such process. The
[plan-anchoring skill](https://github.com/randlee/atm-bd/blob/develop/.claude/skills/plan-anchoring/SKILL.md) helps preserve
and check stated planning requirements across a plan and its development.

### ATM hooks

Profiles supply their task hooks; atm-bd provides the hook and wire contracts
used to register them and return actions or refusals. The
[hook types](https://github.com/randlee/atm-bd/blob/develop/crates/atm-bd-types/src/hook.rs) and
[wire types](https://github.com/randlee/atm-bd/blob/develop/crates/atm-bd-types/src/wire.rs) live in `atm-bd-types`.
See also [ADR-ABD-0001](https://github.com/randlee/atm-bd/blob/develop/docs/atm-bd/adr/ADR-ABD-0001.md).

### Cron integration

Shared [`close_parents` and `assign_actions`](https://github.com/randlee/atm-bd/blob/develop/python/atm_bd/cron_collect.py)
help a profile close eligible parents and build ATM assignments. Lite uses one
28-second deadline for the tick. It reports individual bead problems as skips
and continues with other beads; a failed shared read or expired deadline refuses
the tick with a visible error. See [REQ-ABD-0060](https://github.com/randlee/atm-bd/blob/develop/docs/atm-bd/requirements/REQ-ABD-0060.md),
the
[lite cron](https://github.com/randlee/atm-bd/blob/develop/python/atm_bd_lite/assets/skills/atm-bd-lite/scripts/atm-bd-cron-impl.py).

### Compiler

`atm-bd compile <profile>` statically checks the profile's formulas, routes,
handlers and referenced paths, then writes `compiler.html` and `compiler.json`
under `site/reports/v<version>/<profile>/`. Issues make the command exit nonzero. Use it
as a [CI check](https://github.com/randlee/atm-bd/blob/develop/docs/atm-bd/compile-ci.md) and inspect its report for details;
a passing static check does not execute the team's workflow.

Compilation needs neither a Graphviz binary nor network access. The HTML graph
viewer loads viz.js from a CDN when opened in a browser; see
[REQ-ABD-0059](https://github.com/randlee/atm-bd/blob/develop/docs/atm-bd/requirements/REQ-ABD-0059.md).

### Installation and profile management

`atm-bd install <profile>` installs the profile's assets into a repository.
Declared role files are copied into `.claude/roles/`, `.codex/roles/` and
`.cursor/roles/`. Their SHA-256 checksums are recorded in
`.atm-bd/installed.toml`, so changes can be reported as drift on reinstall.
See [profile installation hooks](https://github.com/randlee/atm-bd/blob/develop/docs/atm-bd/profile-install.md) and
[REQ-ABD-0058](https://github.com/randlee/atm-bd/blob/develop/docs/atm-bd/requirements/REQ-ABD-0058.md).

### Types and contracts

The Rust [`atm-bd-types` crate](https://github.com/randlee/atm-bd/tree/develop/crates/atm-bd-types) contains shared types;
the `atm-bd` Python wheel includes Python bindings and the CLI. Contract
refusals use typed error IDs and provide a remedy appropriate to the operation.
See the [hook contract](https://github.com/randlee/atm-bd/blob/develop/crates/atm-bd-types/src/hook.rs) and
[ADR-ABD-0001](https://github.com/randlee/atm-bd/blob/develop/docs/atm-bd/adr/ADR-ABD-0001.md).

## Profiles

| Profile | Purpose | Details |
| --- | --- | --- |
| atm-bd-lite | Basic reference profile for a dev/QA workflow | [Lite profile](https://github.com/randlee/atm-bd/blob/develop/python/atm_bd_lite/assets/skills/atm-bd-lite/README.md) |
| hexide-bd | Hexide's profile | [hexide-bd](https://github.com/randlee/hexide-bd) |
| atm-bd-orchestration | Orchestration profile and tooling | [atm-bd-orchestration](https://github.com/randlee/atm-bd-orchestration) |

## Build a profile

A profile package supplies a `PhaseProfile` implementation and its assets:
a manifest, role definitions and files, workflow formulas, templates, and
the hooks or cron its process needs. Every profile must include a `README.md`
shipped in its package, as the [lite profile](https://github.com/randlee/atm-bd/blob/develop/python/atm_bd_lite/assets/skills/atm-bd-lite/README.md) does. See the
[profile contract](https://github.com/randlee/atm-bd/blob/develop/crates/atm-bd-types/src/plugin.rs),
[lite manifest](https://github.com/randlee/atm-bd/blob/develop/python/atm_bd_lite/assets/skills/atm-bd-lite/profile.toml), and
[lite roles](https://github.com/randlee/atm-bd/blob/develop/python/atm_bd_lite/assets/roles.toml) for concrete examples.

The framework handles profile discovery and installation, provides shared
contracts and cron helpers, and can register a profile's hooks and cron when a
phase starts. Define the profile's own workflow and run:

```sh
atm-bd compile <profile>
```

Read the generated report and resolve every compiler issue. A zero-issue
report establishes that the compiler's static checks passed; it does not prove
that a live agent run will succeed. The [compiler CI guide](https://github.com/randlee/atm-bd/blob/develop/docs/atm-bd/compile-ci.md)
explains how to keep the check on subsequent changes.

## Install

Install the Python CLI and bindings with Python 3.11 or later:

```sh
pip install atm-bd
```

For Rust projects using the contracts:

```sh
cargo add atm-bd-types
```

Install a profile in the repository where the phase will run; for example:

```sh
atm-bd install atm-bd-lite
atm-bd compile atm-bd-lite
```

See the [lite quick start](https://github.com/randlee/atm-bd/blob/develop/python/atm_bd_lite/assets/skills/atm-bd-lite/README.md) for phase configuration.
Runtime Python dependencies use compatible version ranges and minimum versions
rather than exact pins; consult [pyproject.toml](https://github.com/randlee/atm-bd/blob/develop/pyproject.toml)
and a profile's own requirements when packaging an extension.

## Design records and guarantees

The [requirements](https://github.com/randlee/atm-bd/tree/develop/docs/atm-bd/requirements) and
[architecture decisions](https://github.com/randlee/atm-bd/tree/develop/docs/atm-bd/adr) record the framework's contracts
and rationale. Notable guarantees include:

- Contract refusals identify an error and a remedy.
- A bad individual bead is reported and skipped so other ready beads can proceed;
  a failure to collect shared facts refuses the tick visibly.
- Profile compilation works without network access or a Graphviz executable.

## Releases and contributing

The Python package is published on [PyPI](https://pypi.org/project/atm-bd/)
and the Rust crate on [crates.io](https://crates.io/crates/atm-bd-types).
Changes flow through `develop` to `main`, using merge commits. See the
[publication guide](https://github.com/randlee/atm-bd/blob/develop/docs/publication-continuity.md),
[release manifests](https://github.com/randlee/atm-bd/tree/develop/release), and the repository's
[design records](https://github.com/randlee/atm-bd/tree/develop/docs/atm-bd/adr).
