# Requirement: Role startup lines from atm-bd instructions

**Status:** Draft  
**Version:** 0.3.0  
**Created:** 2026-12-09  
**Last Updated:** 2026-12-09  
**Owner:** Rand Lee  

---

## REQ-ABD-0043: Role startup lines from atm-bd instructions

**Status:** Draft  

### Requirement Statement

`atm-bd instructions --harness <harness>`, where `<harness>` is `claude`, `codex` or `cursor`, prints, for the identity it is given, the role's base directive line and, while a phase is active, the active profile's role lines. The role is the identity's type in the ATM roster. A profile registers roles only in the `[roles]` table of its installed package's `assets/roles.toml`; nothing is copied into the repository. Hooks install is out of scope.

**MUST statements:**

- `atm-bd session-start` MUST get its role lines from `instructions.resolve()`.
- `atm-bd instructions` MUST print the role lines that `instructions.resolve()` returns.
- `atm-bd instructions` MUST accept a `--harness <harness>` option.
- `atm-bd instructions` MUST print the session id that it reads from the hook JSON passed to it on stdin.
- For an identity whose ATM roster role is `qa`, `atm-bd instructions --harness <harness>` MUST print the line `Read .<harness>/agents/quality-mgr.md for your directive`.
- For an identity whose ATM roster role is `<role>`, other than `qa`, `atm-bd instructions --harness <harness>` MUST print the line `Read .<harness>/agents/<role>.md for your directive`.
- `atm-bd instructions` MUST print the `Read .<harness>/agents/` line in a repository that has no `.atm-bd/` directory.
- For each active phase <phase> of profile <profile>, atm-bd instructions MUST print the line `<profile> active on phase <phase>; read <role file>`.
- For the phase file's `phase_lead`, `atm-bd instructions` MUST print the `phase-lead` role's lines in addition to the lines for the identity's roster role.
- For an identity that is not in the ATM roster, `atm-bd instructions` MUST print one line on stderr.

**MUST NOT statements:**

- For an identity that is not in the ATM roster, `atm-bd instructions` MUST NOT print a role line to stdout.
- While no phase is active, `atm-bd instructions` MUST NOT print a line that names a profile.
- `atm-bd install` MUST NOT write a role file into the repository.
- The `.atm-bd/installed.toml` file MUST NOT contain a roles section.
- A profile's `assets/profile.toml` MUST NOT contain a `[startup]` table.
- A profile's `policy.toml` MUST NOT contain a key whose name ends in `_startup`.
- The `atm_bd` Python package MUST NOT contain a `roles/` directory of base role files.

### Rationale

One producer, `instructions.resolve()`, keeps `atm-bd session-start` and `atm-bd instructions` from drifting apart; Rand's global session-start scripts will later make one call to `atm-bd instructions --harness <h>`. The base directive line names the agent file of the harness in use, so it needs the harness and never depends on `.atm-bd/`; `qa` maps to `quality-mgr` as the only entry in a built-in exception table. Role extension files are read from the installed profile package, the single source of truth for each profile, so per-repo copies, their tracking in `.atm-bd/installed.toml`, and the core base role files are deleted. A profile registers a role only in `roles.toml` `[roles]`, under any role name, including roles only that profile uses, and `profile.toml` gains no fields. The unused `[startup]` table, `*_startup` policy strings and `Profile.startup` field are deleted because nothing reads them. The phase lead keeps its `phase-lead` lines, but its roster role's base line is never lost. An identity missing from the roster is reported on stderr instead of being swallowed.

### Success Criteria

**Acceptance Criteria:**

- [ ] Session id: with a hook JSON whose session id is `test-session` passed on stdin, and no session option on the command line, `atm-bd instructions --harness claude` prints `test-session`.
- [ ] qa with no active phase: `atm-bd instructions --harness claude` for a roster `qa` identity prints exactly `Read .claude/agents/quality-mgr.md for your directive` and no line that names a profile.
- [ ] qa with an `atm-bd-lite` phase `sample` active: the same command prints exactly `Read .claude/agents/quality-mgr.md for your directive` and `atm-bd-lite active on phase sample; read <absolute path of the file that atm-bd-lite's installed roles.toml [roles] qa key names>`.
- [ ] Phase lead: for phase `sample`'s `phase_lead` with roster role `<role>`, the command prints `Read .claude/agents/<role>.md for your directive` and also the `phase-lead` role's line `atm-bd-lite active on phase sample; read <absolute path of the file that roles.toml [roles] phase-lead names>`.
- [ ] Profile-only role: for a roster role named only in a test profile's `roles.toml` `[roles]` table, with that profile active on phase `sample`, the command prints `Read .claude/agents/<role>.md for your directive` and `<profile> active on phase sample; read <absolute path of the file that key names>`.
- [ ] General-purpose or unknown identity: for an identity not in the ATM roster, the command prints no role line to stdout and exactly one line to stderr.
- [ ] claude vs codex harness: for a roster `qa` identity, `--harness claude` prints `Read .claude/agents/quality-mgr.md for your directive` and `--harness codex` prints `Read .codex/agents/quality-mgr.md for your directive`.
- [ ] In a test repository with no `.atm-bd/` directory, the line `Read .claude/agents/quality-mgr.md for your directive` is still printed for a roster `qa` identity.
- [ ] After `atm-bd install` into a fresh test repository, no role file exists in the repository and `.atm-bd/installed.toml` has no roles section.

### Dependencies

**Related:**

- REQ-ABD-0041

### Implementation Notes

Source: atm-bd role startup, final design v3, arch-ai for Rand Lee, 9 Dec 2026 (`~/.config/atm/share/sc-ai/atm-bd-startup-design-v3.md`). It supersedes version 0.2.0 of this record: per-repo role copies, `quality-mgr.<profile>.md` install paths and the `phase-<x> in progress` line are gone. A profile is an installed Python package found by entry point `atm_bd.plugins`, plus the built-in lite profile. Deletions D1 to D3: lite `profile.toml` `[startup]`, the `*_startup` strings in `policy.toml` and `Profile.startup` (plugin.rs:34); per-repo role copies in plugins.py:233-290 and their tracking (159-164, 204, 354-355), the roles section of `.atm-bd/installed.toml`, and instructions.py:126-137; `atm_bd/roles/*.md` and the `quality-mgr.md` to `qa` filename special case (plugins.py:238). Rewrite, not delete, the tests that used them: test_core_profile.py:85-91, test_cli.py:192-321, and the CI check ci.yml:45-46. Line c changes the Rust default (plugin.rs:269), the Python default (profile.py:96) and the type stubs (stubs/atm_bd_types.pyi:501, src/python/stub.rs:91, tests/fixtures/contract/*.pyi:501) together. Line a (session id): `atm-bd instructions` takes the session id from the hook's stdin JSON, passed through, with no new flag; arch-ai, 9 Dec 2026, msg 01M9DDA18TGKGBS0EJCFAVDYD3. Line c is one printed line per active phase, `<profile> active on phase <phase>; read <role file>`; arch-ai, msg 01M9DEJ6XE7M68848FRM9P8N8N. The roster error goes to stderr, not swallowed in runner.py:26-28. Hooks install stays untouched.
