# Startup instructions and installation map

Status: design for Rand's review, 9 December
2026. Baseline: `develop` at `71d0c6d`. This
document describes the intended startup contract
and records the current installation, followed by
proposals. It changes no code or records. Rand's
later rulings in ATM message
`01M9DY7PMHG990FG3EAY4D5PSS` supersede
conflicting details in the earlier v3 design and
draft requirements.

## 1. Startup contract

### One role-selection rule

Resolve the caller's role from the team's roster.
When a profile phase is active for that team,
select role registrations and startup prompts
from that profile. When no phase is active,
select them from atm-bd defaults. Apply the same
lookup to every role, including a role known only
to a profile. Do not select a prompt by identity
name, harness special case, or a `qa` exception.
A role absent from the selected source emits no
role prompt; do not invent one or fall back to
another source. Report an invalid roster or
inaccessible profile as an actionable error
rather than pretending there is no phase.

The phase-lead is an additional phase role when
the phase configuration names this identity as
phase lead. Resolve its prompt through the same
selected source and emit it after the roster
role's prompt when registered. A roster role
literally named `phase-lead` is looked up once,
not twice. With no active phase, the default
source can still define a `phase-lead` roster
role.

### Identity line and missing environment

The first line uses the variable names literally,
with values substituted:

```text
SESSION_ID=<id> ATM_TEAM=<team> ATM_IDENTITY=<identity>
```

| Inputs | Exact line or result |
| --- | --- |
| All three set | `SESSION_ID=<id> ATM_TEAM=<team> ATM_IDENTITY=<identity>` |
| `SESSION_ID` absent, team and identity set | `ATM_TEAM=<team> ATM_IDENTITY=<identity>` |
| `ATM_TEAM` absent | No ATM lines, regardless of identity; a standalone `SESSION_ID=<id>` may be printed when present. |
| Team set, identity absent | `ATM_TEAM is defined and ATM_IDENTITY is not defined; notify the user immediately` |

No role or phase lines follow the
missing-identity warning. Treat empty values as
absent. The session is optional; do not print an
empty assignment. The warning belongs in injected
context, so the agent can act on it. The global
Claude hook currently gets session ID from its
input, derives team and identity from environment
or repo configuration, and formats its own
context; the contract above is the later ruling
for this command, not a claim that the existing
hook already emits this line. Rand will add calls
to his global scripts by hand. No installer edits
or installs hooks, now or later.

### Exact example lines for review

These are concrete expected output fixtures, not
today's implementation. Each cell lists all
stdout lines in order, separated by `<br>`. The
fixture uses `SESSION_ID=s1`, `ATM_TEAM=sample`,
identity `agent1`, `--harness claude`, and a
roster role shown in the first column. `p1` is an
active phase of a hypothetical profile `example`
whose manifest registers each shown role to the
matching file under `/profiles/example/roles/`.
The profile has elected the prompts shown below.
The phase-lead column represents a roster role
named `phase-lead`; the additional phase-lead
case follows the table. `auditor` is deliberately
profile-only, absent from defaults. The exact
example prompt format is a fixture value supplied
by the selected source, not a second hard-coded
lookup rule.

| Roster role | No phase active | Profile `example` phase `p1` active |
| --- | --- | --- |
| lead | `SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1`<br>`Read .claude/agents/lead.md for your directive` | `SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1`<br>`example active on phase p1; read /profiles/example/roles/lead.md` |
| phase-lead | `SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1`<br>`Read .claude/agents/phase-lead.md for your directive` | `SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1`<br>`example active on phase p1; read /profiles/example/roles/phase-lead.md` |
| dev | `SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1`<br>`Read .claude/agents/dev.md for your directive` | `SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1`<br>`example active on phase p1; read /profiles/example/roles/dev.md` |
| qa | `SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1`<br>`Read .claude/agents/qa.md for your directive` | `SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1`<br>`example active on phase p1; read /profiles/example/roles/qa.md` |
| architect | `SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1`<br>`Read .claude/agents/architect.md for your directive` | `SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1`<br>`example active on phase p1; read /profiles/example/roles/architect.md` |
| sanity | `SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1`<br>`Read .claude/agents/sanity.md for your directive` | `SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1`<br>`example active on phase p1; read /profiles/example/roles/sanity.md` |
| publisher | `SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1`<br>`Read .claude/agents/publisher.md for your directive` | `SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1`<br>`example active on phase p1; read /profiles/example/roles/publisher.md` |
| auditor (profile-only) | `SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1` | `SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1`<br>`example active on phase p1; read /profiles/example/roles/auditor.md` |

If `agent1` is a `dev` and is also configured as
phase lead for `p1`, the fixture produces exactly
these lines, in this order:

```text
SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1
example active on phase p1; read /profiles/example/roles/dev.md
example active on phase p1; read /profiles/example/roles/phase-lead.md
```

For Codex or Cursor the default directive uses
`.codex/agents/` or `.cursor/agents/`,
respectively, and otherwise the same rule
applies. A profile controls its own prompt and
may use harness-specific paths. The installed
lite profile at the baseline only maps `qa` to
`roles/quality-mgr.atm-bd.md`; the above example
does not claim lite currently registers the other
roles. Rename that profile asset and its
references as part of the later `quality-mgr` to
`qa` change. For multiple active phases, apply
the active profile lookup once per phase in
stable phase-name order, keeping each phase's
roster role before its optional phase-lead role.
No default prompt is added alongside active
profile prompts.

### Expanded output fixtures

The following blocks contain the same complete
output as the table, with line boundaries visible.

**lead, no active phase**

```text
SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1
Read .claude/agents/lead.md for your directive
```

**lead, example phase p1 active**

```text
SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1
example active on phase p1; read /profiles/example/roles/lead.md
```

**phase-lead, no active phase**

```text
SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1
Read .claude/agents/phase-lead.md for your directive
```

**phase-lead, example phase p1 active**

```text
SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1
example active on phase p1; read /profiles/example/roles/phase-lead.md
```

**dev, no active phase**

```text
SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1
Read .claude/agents/dev.md for your directive
```

**dev, example phase p1 active**

```text
SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1
example active on phase p1; read /profiles/example/roles/dev.md
```

**qa, no active phase**

```text
SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1
Read .claude/agents/qa.md for your directive
```

**qa, example phase p1 active**

```text
SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1
example active on phase p1; read /profiles/example/roles/qa.md
```

**architect, no active phase**

```text
SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1
Read .claude/agents/architect.md for your directive
```

**architect, example phase p1 active**

```text
SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1
example active on phase p1; read /profiles/example/roles/architect.md
```

**sanity, no active phase**

```text
SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1
Read .claude/agents/sanity.md for your directive
```

**sanity, example phase p1 active**

```text
SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1
example active on phase p1; read /profiles/example/roles/sanity.md
```

**publisher, no active phase**

```text
SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1
Read .claude/agents/publisher.md for your directive
```

**publisher, example phase p1 active**

```text
SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1
example active on phase p1; read /profiles/example/roles/publisher.md
```

**auditor, no active phase**

```text
SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1
```

**auditor, example phase p1 active**

```text
SESSION_ID=s1 ATM_TEAM=sample ATM_IDENTITY=agent1
example active on phase p1; read /profiles/example/roles/auditor.md
```

### Missing roster member: injected recovery

When a valid team exists but the identity is
missing from its roster, emit the identity line
followed by these actionable context lines. Fill
each placeholder from the current environment or
discovery; do not emit placeholder values as
executable commands. The role `<role>` is the
intended team role, not a harness.

```text
<identity> is not in the roster for <team>.
Run atm teams add-member <team> <identity> --agent-type <role> --backend <backend> with this agent's harness (<harness>) and the lead's or another member's backend; see the new-member reference below.
Run atm doctor --team <team> and fix the reported new-member issues using the reference below.
Run atm send <lead>@<team> "<identity> has joined the team" --requires-ack.
```

The installed `atm teams add-member --help`
offers no harness flag. Do not silently pass a
nonexistent `--harness` or overload
`--agent-type` with `claude` or `codex`.
Determine how the installed ATM version records
harness before promising this command satisfies
the harness registration; if no supported
interface exists, report that gap and do not
claim it was set. The reference below is the
requested new-member reference for this design;
it should become an installed help topic or an
accessible maintained document before the startup
text depends on it.

### New-member reference: roster and pane

1. Confirm `ATM_TEAM`, `ATM_IDENTITY`, the lead, and the intended role.
   Inspect `atm members --team <team> --json`. Never add an identity to a
   different team merely because the current team cannot be read.
2. Inspect the lead's or peers' registered backend and the current harness.
   The harness is `claude` or `codex`; the backend is `herdr` or `tmux`.
   These are different pieces of information. Use the backend already used by
   the team and an ATM-supported mechanism for the actual harness.
3. For Herdr, discover the current live pane and its agent name using the
   installed Herdr CLI. Give the agent the intended unique identity when needed.
   `--alias` selects the live Herdr agent target and `--session` is optional.
   An example, after replacing all placeholders, is:

   ```sh
   atm teams add-member <team> <identity> --agent-type <role> --backend herdr --alias <identity>
   ```

4. For tmux, discover the actual pane target and pass it explicitly:

   ```sh
   atm teams add-member <team> <identity> --agent-type <role> --backend tmux --target <pane>
   ```

5. Run `atm doctor --team <team>`. Use its concrete findings to repair an
   unnamed or mismatched Herdr agent, an incorrect tmux target, or other
   new-member configuration. Do not rename an arbitrary pane: establish which
   pane hosts the identity. Rerun doctor and verify the member is visible.
6. Send the lead's join message with `--requires-ack`, then confirm delivery.
   The lead's name must come from the valid roster/configuration. If it cannot
   be determined, report the blocker instead of guessing a recipient.
7. `atm help identity`, `atm teams add-member --help`, and `atm doctor --help`
   describe the installed CLI. The observed CLI uses `--requires-ack`.

### Rename and record impact

The default `qa` directive becomes
`.claude/agents/qa.md`, and equivalent harness
paths use the same role name. Rename
`quality-mgr` throughout atm-bd, including
shipped directives, profile role assets,
references and tests; there is no exception
table. Hexide and other repositories own their
own renames. This design does not itself rename
files. Draft REQ-ABD-0043 through 0046 and
REQ-ABD-0038 contain earlier decisions: revise
them only after design approval. In particular,
the old lowercase session format, always-on base
directive, `quality-mgr` mapping, and
package-only role paths are not the new contract.

## 2. Installation map

### Method and scope

Built the baseline wheel from `71d0c6d` in a
temporary virtual environment. Ran `atm-bd
install atm-bd-lite --repo <scratch-repo>` with a
fresh temporary `HOME` and `ATM_HOME`; inspected
the scratch repository. The home used for
building also acquired Rust build caches, which
are build artifacts, not an `atm-bd install`
destination. The map below distinguishes baseline
observation, existing user-owned global files,
and future proposals. A profile can add other
assets or language packages; the observed default
lite profile did not.

### Claude harness

| Location | Owner / status | Purpose |
| --- | --- | --- |
| `~/.claude/scripts/session-start.py` | Existing user-owned global script; installer does not write it | Builds session-start context. Rand manually adds any future `atm-bd instructions --harness claude` call. |
| `~/.claude/settings.json` and global hooks | Existing harness configuration; installer does not write it | User controls hook invocation; no scripted hook installation. |
| `<repo>/.claude/skills/atm-bd-lite/SKILL.md` | Observed install | Skill entry point and agent workflow instructions. |
| `<repo>/.claude/skills/atm-bd-lite/scripts/` | Observed install | Lite task assign/start/close and cron wrappers, implementations, bootstrap and ownership helpers. |
| `<repo>/.claude/skills/atm-bd-lite/templates/` | Observed install | Dev, QA, land, close and refusal message templates. |
| `<repo>/.claude/skills/atm-bd-lite/{profile,policy}.toml` | Observed install | Copied lite manifest and policy used by the skill. |
| `<repo>/.claude/skills/atm-bd-lite/diagrams/` | Observed install | Cron and task hook diagrams. |
| `<repo>/.claude/agents/qa.md` | Required default directive after rename; not produced by observed lite install | Default `qa` directive when no profile phase is active. |
| `<repo>/.claude/agents/`, `references/` | Conditional profile assets | Generic installer copies these trees if a profile supplies them, except registered role files. |

### Codex harness

| Location | Owner / status | Purpose |
| --- | --- | --- |
| `~/.codex/` global configuration and hooks | User-owned; installer does not write them | Codex session configuration; a future instructions call is added manually. |
| `<repo>/.codex/skills/atm-bd-lite/` | Observed install | Same skill entry, scripts, templates, manifest, policy and diagrams as Claude. |
| `<repo>/.codex/agents/qa.md` | Default directive target after rename; not produced by observed lite install | `qa` directive for the Codex harness without an active phase. |
| `<repo>/.codex/agents/`, `references/` | Conditional profile assets | Copied only when supplied by a profile or selected marketplace language package. |

### Cursor harness

| Location | Owner / status | Purpose |
| --- | --- | --- |
| `~/.cursor/` global configuration | User-owned; installer does not write it | Cursor's own configuration. |
| `<repo>/.cursor/skills/atm-bd-lite/` | Observed install | Same lite skill content as the other two harnesses. |
| `<repo>/.cursor/agents/qa.md` | Default directive target after rename; not produced by observed lite install | `qa` directive for Cursor without an active phase. |
| `<repo>/.cursor/agents/`, `references/` | Conditional profile assets | Generic installer destinations for supplied profile or marketplace assets. |

### Hermes and other harnesses

| Location | Owner / status | Purpose |
| --- | --- | --- |
| `~/.hermes/` and `<repo>/.hermes/` | No write observed or specified by the baseline installer | Hermes-owned files; no Hermes harness is supported by the current instructions CLI. |
| Other harness global or repo directories | No write observed or specified | Add explicit support and a verified map before relying on it. |

Do not move the skill destinations `.claude`,
`.codex`, and `.cursor`. The table's default
directive destinations are design targets, not
proof that this baseline installer creates them.
Delivery of the defaults must be resolved in
implementation without installing global hooks.

### Shared profile and repo files

| Location | Owner / status | Purpose |
| --- | --- | --- |
| Python environment `site-packages/atm_bd/` and `atm_bd_types/` | Wheel installation, not repo install | CLI, orchestration and native types. |
| Python environment `site-packages/atm_bd_lite/assets/` | Wheel installation | Registered lite assets and role manifest; current runtime role lookup source. |
| `<repo>/.atm-bd/installed.toml` | Observed install | Version, interpreter, copied asset paths and SHA-256 hashes for upgrade/stale tracking. |
| `<repo>/.atm-bd/python` | Observed install | Absolute interpreter used by installed hook bootstraps. |
| `<repo>/.beads/formulas/` | Conditional | Destination for profile formula files, if supplied; none in observed lite install. |
| `<repo>/.atm-bd/phase-<phase>.toml` | Phase configuration, not created by this install | Team, profile and phase settings used at runtime. |
| `<repo>/.atm.toml` | User/team configuration, not created by this install | ATM team and identity configuration. |
| `$ATM_HOME/.atm-bd/profiles/<profile>/` | Proposal below; not the baseline | Proposed shared profile configuration and role/template source. |

The baseline registry discovers the built-in lite
profile and installed Python entry points. It
reads `assets/roles.toml` from the package;
declared role files are excluded from the generic
asset copy. The installed skill's own `profile`
and `policy` copies are therefore separate from
that role registry. Generic upgrade logic tracks
paths and hashes, warns before replacing locally
edited tracked files, and may remove stale
tracked assets. It is not a guarantee of
preserving edits. Existing per-repo copies will
not be cleaned up by this work; cleanup is
deferred to the PyPI release. No hook scripts or
user global settings are installed by `atm-bd
install`.

### Observed lite asset inventory

| Group under each `<repo>/.<harness>/skills/atm-bd-lite/` | Contents and purpose |
| --- | --- |
| Skill | `SKILL.md`: workflow entry point. |
| Manifest and policy | `profile.toml`, `policy.toml`: stage/hook/template mapping and policy. |
| Diagrams | `cron.d2`, `task-assign.d2`, `task-start.d2`: workflow illustrations. |
| Hook scripts | `atm-bd-task-{assign-hook,start-hook,hook}.py` and corresponding `-impl.py`: assignment, start and close handlers. |
| Cron and helpers | `atm-bd-cron.py`, `atm-bd-cron-impl.py`, `atm_bd_bootstrap.py`, `ownership.py`: scheduling, bootstrap and ownership. |
| Templates | `dev.xml.j2`, `qa.xml.j2`, `land.xml.j2`, `dev-close.md.j2`, `qa-pass.md.j2`, `qa-findings.md.j2`, `land-close.md.j2`, `refuse.md.j2`: stage and outcome messages. |

The three harness copies in this observation are
identical in layout. Each file's hash is recorded
separately in `.atm-bd/installed.toml`; the paths
in that record are not evidence that global
harness files were changed.

## 3. Proposal: shared profile configuration

Install profile configuration under
`$ATM_HOME/.atm-bd/profiles/<profile>/`,
defaulting `ATM_HOME` to the user's home. This is
a proposed design, not current behavior. The
global location is shared across repositories; do
not move harness skill installation.

| Proposed path | Ownership | Use |
| --- | --- | --- |
| `profiles/<profile>/user/` | User editable, preserved | `profile.toml`, policy, templates and role registrations/files that the user chooses to edit. |
| `profiles/<profile>/dist/` | Installer managed, never edited | Versioned defaults and packaged implementation assets. |
| `profiles/<profile>/install-state.toml` | Installer managed | Installed version and hashes needed to plan upgrades. |

Runtime must read one resolved source of truth
for every configuration item, including
`profile.toml`, templates, policy and roles. A
practical arrangement is to copy editable
defaults into `user/` on initial install and
always read that tree; `dist/` holds upgrade
candidates and executable defaults only, not a
second fallback configuration at runtime. An
upgrade preserves existing user files and adds
new files when absent. It reports conflicts and a
proposed merge when upstream defaults change.
`--overwrite` explicitly replaces user files;
`--dry-run` reports every create, preserve,
replace, and conflict without writing. Support
both flags on install and upgrade, including
their combination. Specify atomic writes,
validation before replacement and rollback on
failure in the implementation plan. Symlink and
path containment validation must prevent writes
outside the chosen profile root.

This proposal requires revising REQ-ABD-0038 and
0046 after approval: package assets currently
provide the installed role source, whereas the
new home profile would do so. It also requires
explicit migration of runtime readers and tests
before any old copy is removed. The later PyPI
cleanup is a separate decision. Existing profiles
and multiple teams sharing one `ATM_HOME` require
an explicit conflict and version policy; do not
silently change their config.

## 6. Proposal: audit `profile.toml` and TOML reader

At the baseline, lite's manifest contains `name`,
`stages`, `policy`, `cron`, `[hooks]` and
`[templates]`. The manifest points to paths that
also occur in code and the copied skill tree.
Audit actual consumers before removing a key;
name and stage identifiers are useful only if a
reader needs them. A path that can be derived
reliably should have one owner, and roles belong
in the role manifest rather than duplicated in
profile metadata. Keep policy and templates as
distinct files referenced once by the chosen
configuration.

| Field/group | Proposed audit question |
| --- | --- |
| `name` | Is the entry-point/profile key authoritative, and is this field checked against it? |
| `stages` | Is stage ordering read at runtime or duplicated in code or policy? |
| `policy`, `cron` | Are these paths consumed dynamically, and can one source resolve them? |
| `[hooks]` | Does registration read these paths, or does a hard-coded mapping duplicate them? |
| `[templates]` | Are all listed keys consumed, and are template references defined in one place? |
| roles | Keep one role map; do not repeat role paths in this manifest. |

`Cargo.lock` pins `sc-config` 0.4.0; this
observation does not establish the latest
available release or that its API handles this
profile schema. Investigate its current
documented API and compatibility before choosing
it. Compare schema validation, useful errors,
path handling, version constraints, Python
bindings, round-trip preservation of user
comments and edits, and deployment cost. The
current Python installer uses `tomlkit` for
editable TOML; replacing it without round-trip
support could destroy user formatting. Select one
reader only if it meets those requirements, and
record any remaining boundary between Rust and
Python. This is an open question for the
implementation, not a commitment to a dependency
change.

## Review and verification checklist

- Review all sixteen role/state cells and the additional phase-lead example.
- Verify the no-team, no-session and missing-identity outputs independently.
- Exercise a missing member using each supported harness and backend.
- Verify the help topic or published reference is accessible from startup.
- Verify `qa` is named consistently and no `quality-mgr` exception survives.
- Check the selected profile supplies the entire active-phase prompt.
- Verify profile-only roles use the same lookup and have no invented default.
- Check several phases and phase-lead ordering with controlled fixtures.
- Install into a fresh repo with a fresh temporary home and inspect both trees.
- Verify no global hook file was created, modified, or installed.
- Verify the three harness skill directories retain their current locations.
- Check upgrades preserve user edits, and dry-run has no writes, once implemented.
- Reconcile affected records only after Rand approves this design.
