# Decision: Global startup hook and role prompt resolution

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-05  
**Last Updated:** 2026-12-05  
**Owner:** Rand Lee  
**Decision Date:** 2026-12-05  

---

## ADR-ABD-0007: Global startup hook and role prompt resolution

**Status:** Draft  

### Context

At startup or compaction an agent needs references for every phase it is working on. Existing user-level scripts already supply session information. A second hook in a repository could repeat their output. The replacement must retain the scripts’ behavior across three harness configurations while leaving repository installation free of writes to `HOME`. The instructions come from plugins, but the facts used to select them come from the phase file and roster. Selection must also work when no phase is active.

### Decision

`atm-bd` ships the global user-level session hook for `claude`, `codex` and `cursor`. Given event JSON on stdin, `atm-bd session-start --harness claude|codex|cursor` produces the selected harness’s output shape. Its output begins with the ATM and SESSION lines. `claude` and `codex` receive startup and compaction events. Cursor is startup-only because it has no post-compaction event.

The replacement starts with unchanged copies of `~/.scripts/session_start_shared.py`, `~/.claude/scripts/session-start.py` and `~/.codex/scripts/session-start.py` in `python/atm_bd/session_start/`. The scripts and their existing tests, including `test_session_start_shared.py`, must be in `atm-bd` before pointer lines are added. The replacement retains every old hook behavior, including session records, MRU behavior, the handling of `.atm.toml [startup] extras`, and the tmux warning. Each of the three source paths continues to hold its original file until Rand removes that file.

Role text lives in plugins. Each plugin supplies one set today. Alternate versions are deferred until later. For each active phase, first compare the agent’s name with `phase-lead` in the phase file. A match selects `phase-lead`. Otherwise, a roster `agent_type` of `dev` selects `dev`, `architect` selects `architect`, and `qa` selects `qa`. The default file for `publisher` is `publisher.md`. Emit one pointer line for an active phase only when its plugin declares the resolved role and that role file exists. If no active phase’s plugin declares the resolved role, use the base file if it exists and emit one pointer line; if the base file is absent, emit no pointer line. A missing role file for a phase whose plugin declares the role produces no pointer for that phase.

User-level installation requires the separate, explicit command `atm-bd install-hooks`. A repo install must make no writes to `HOME`. The user-level command installs the hook in the following locations.

| Harness | Configuration file | Entry edited |
| --- | --- | --- |
| `claude` | `~/.claude/settings.json` | `SessionStart` |
| `codex` | `~/.codex/hooks.json` | `SessionStart` |
| `cursor` | `~/.cursor/hooks.json` | `sessionStart` |

`atm-bd install-hooks` prints the Codex trust step. Before it edits a configuration file, it backs up that file. Only the old session-start entries are replaced. `atm-bd install-hooks` is idempotent; running it again against the installed configuration yields the same hook entries. With `--dry-run`, the command shows the diff.

### Rationale

A single user-level hook can retain the session output and append the phase references in the required order. The harness argument selects the output format without changing which roles are resolved. The phase file identifies the lead even when the lead also has a roster agent type, and the remaining mappings follow the roster. Each pointer refers to text supplied by its plugin.

### Consequences

**Positive:**

- Even with several active phases, the agent receives a separate reference for each one after its session information.

**Negative:**

- A repo install alone leaves users with a separate hook installation to perform and, for Codex, a trust step.

### Alternatives Considered

#### Alternative 1: Hooks in each harness’s repository configuration

**Description:**

Have repo install register the hook separately in each harness’s project configuration.

**Why Rejected:**

Rand's revised ruling selects the global user-level session hook shipped by `atm-bd` in place of repo-level per-harness hooks.

#### Alternative 2: Keep role text in `.atm.toml [startup]`

**Description:**

Put the role instructions in the repository startup extras.

**Why Rejected:**

Rand’s 11:16 ruling, relayed by arch-ab at 11:20, says role text lives in the atm-bd profile/plugin, not `.atm.toml`.

#### Alternative 3: Assign roles in a phase-file `[roles]` table

**Description:**

Read role assignments from a table in the phase file.

**Why Rejected:**

The phase file is needed to select the named lead. For `dev`, `architect` and `qa`, the assignment is already available from the roster’s `agent_type`.

#### Alternative 4: Inject file contents and refuse ambiguous no-phase lookup

**Description:**

Print the role file contents. Without `--phase`, if several active phases’ plugins declare the requested role, refuse instead of selecting one.

**Why Rejected:**

Rand’s revised ruling emits one pointer line for each active phase whose plugin declares the resolved role, so several matching phases produce several references rather than a refusal.
