# Requirement: A profile is one class of profile methods, and the core dispatches each command to one of them

**Status:** Draft  
**Version:** 0.2.0  
**Created:** 2026-12-05  
**Last Updated:** 2026-12-19  
**Owner:** Rand Lee  

---

## REQ-ABD-0036: A profile is one class of profile methods, and the core dispatches each command to one of them

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- The `PhaseProfile` protocol MUST declare every profile method.
- The Rust profile trait MUST declare the profile methods `install`, `start`, `stop`, `validate`, `cron`, `queues`, `console` and `session_context`.
- `atm-bd install <profile>` MUST call the `install` method of the profile that the command names.
- For a command given with `--phase <x>`, the core MUST call the method of the profile that the phase file of phase `<x>` names.
- The core MUST provide a default for every profile method.
- `atm-bd --version` MUST print `atm-bd <version>`.
- The output of `atm-bd profiles` MUST include the version of every installed profile.
- After any `atm-bd install`, the core MUST write `.atm-bd/installed.toml`.

### Rationale

The core knows no profile: a profile is a package of files plus one class, so each command reaches profile behaviour through one method, and a profile overrides only what differs.

### Success Criteria

**Acceptance Criteria:**

- [ ] The members of the `PhaseProfile` protocol are `hook_adapters() -> dict[str, Callable[[dict[str, str]], dict]]`, `install(ctx) -> list[str]`, `upgrade(ctx, *, from_version: str, to_version: str) -> list[str]`, `start(ctx) -> list[AtmCommand]`, `stop(ctx) -> list[AtmCommand]`, `cancel(ctx, reason: str) -> None`, `validate(ctx) -> list[Finding]`, `cron(ctx) -> list[AtmCommand]`, `queues(ctx) -> int`, `console(ctx) -> int` and `session_context(ctx, role: str) -> list[str]`.
- [ ] The Rust profile trait is the trait in atm-bd-types; it declares the subset of the profile methods it serves: `install`, `start`, `stop`, `validate`, `cron`, `queues`, `console` and `session_context`.
- [ ] With a test profile that records its calls, `atm-bd install <test-profile>` calls its `install` method once, with `--rust` and without it.
- [ ] With the same profile named by a phase file, `atm-bd start`, `stop`, `verify`, `cron`, `queues` and `console`, each with `--phase <x>`, call `start`, `stop`, `validate`, `cron`, `queues` and `console` respectively.
- [ ] With the same profile, `atm-bd session-start --harness <h>` calls `session_context` once for each active phase of that profile and each of the caller's roles in that phase (its roster role, plus `phase-lead` for the phase lead, per REQ-ABD-0045).
- [ ] A test profile that overrides no method accepts each of those calls.
- [ ] With a test profile that overrides no `console`, `atm-bd console --phase <x>` prints `console: not implemented for <profile>`.
- [ ] With a test profile that overrides no `queues`, `atm-bd queues --phase <x>` prints the REQ-ABD-0090 report.
- [ ] With a test profile that overrides `queues`, `atm-bd queues --phase <x>` calls that profile's `queues` method.
- [ ] `atm-bd --version` prints `atm-bd <version>` and calls no profile method.
- [ ] With two profiles installed, `atm-bd profiles` lists both, each with the version in its `profile.toml`, and calls no profile method.
- [ ] After `atm-bd install <test-profile>`, with `--rust` and without it, `.atm-bd/installed.toml` records the atm-bd version and the interpreter, including when the profile overrides no `install`; it names `<test-profile>` only when the default `install` runs.

### Dependencies

**Related:**

- REQ-ABL-0018

### Implementation Notes

Source: the atm-bd extensibility design (MVP), locked by Rand Lee, 5 Dec 2026 15:33 PT ("agree to the design"), sections CLI reference and What a profile is; console is orchestration only for the MVP (Rand Lee, 5 Dec 2026 15:23). A profile is a Python package that registers one `atm_bd.plugins` entry point. Hooks are not methods: a profile ships `task.close`, `task.assign` and `task.start` as plain Python files. `cron` is the method behind `atm-bd cron --phase <x>`, one tick; phase start starts the profile's cron (REQ-ABL-0018).

Revision, 19 Dec 2026: the `queues` method returns the exit status (`queues(ctx) -> int`); its core default is the copied queues command (ADR-ABD-0011); the method list now matches the `PhaseProfile` protocol.
