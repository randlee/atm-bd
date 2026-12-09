# Requirement: Only an explicit atm-bd install-hooks writes the global session hooks

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-08  
**Last Updated:** 2026-12-09  
**Owner:** Rand Lee  

---

## REQ-ABD-0042: Only an explicit atm-bd install-hooks writes the global session hooks

**Status:** Draft  

### Requirement Statement

The global session hook files are `~/.claude/settings.json`, `~/.codex/hooks.json` and `~/.cursor/hooks.json`. They are shared by every tool on the machine, so atm-bd changes them only when asked to, and then changes only its own entry.

**MUST statements:**

- In a global session hook file, `atm-bd install-hooks` MUST write the atm-bd session-start entry.
- `atm-bd install-hooks` MUST keep every other entry of each global session hook file unchanged.
- `atm-bd install-hooks` MUST print the diff of each file it changes.
- When the atm-bd entry runs an existing file from another install, `atm-bd install-hooks` MUST refuse with a typed error.
- That refusal MUST name `atm-bd install-hooks --force` as its remedy.
- `atm-bd install-hooks --force` MUST point the atm-bd entry at the interpreter running it.
- When the interpreter running it is in a temp directory or a git checkout, `atm-bd install-hooks` MUST refuse with a typed error.
- A `PHASE_BEADS_INVALID` error about one bead MUST name that bead.
- When a `PHASE_BEADS_INVALID` error is about no single bead, it MUST name `none` as its bead.
- A `PHASE_BEADS_INVALID` error MUST name the rule that was broken.

**MUST NOT statements:**

- `atm-bd install <profile>` MUST NOT write a global session hook file.
- `atm-bd install-hooks` MUST NOT change a global session hook file that holds a global session-start script.

### Rationale

Rand Lee, 8 Dec 2026 (via ab-lead): "You can't rewrite the global session hooks without very careful maintenance." On 7 Dec, installing a profile from develop rewrote all three files to point at the venv that ran the install, and ab-lead restored them from their backups. Other tools' entries live in the same files, so atm-bd edits its own entry in place and nothing else. An entry that points at another existing interpreter belongs to an install someone may still use, so replacing it needs `--force`. Rand Lee, 9 Dec 2026 (via arch-ai and ab-lead): the global session-start scripts `~/.claude/scripts/session-start.py` and `~/.codex/scripts/session-start.py` are his; on 7 Dec a test install replaced them with a test venv in a temp directory. A file that runs one of them is left as it is, and a hook never points at an interpreter that a temp-dir cleanup or a checkout change can remove.

### Success Criteria

**Acceptance Criteria:**

- [ ] With an isolated HOME, `atm-bd install <profile>` leaves all three files absent or byte-for-byte unchanged.
- [ ] With files that hold other entries, `atm-bd install-hooks` leaves every other entry, and its position, unchanged, and adds or replaces only the atm-bd entry.
- [ ] `atm-bd install-hooks` prints a unified diff for each file it changes; a second run prints no diff and changes nothing.
- [ ] With an atm-bd entry whose interpreter is an existing file outside the running interpreter's bin directory, `atm-bd install-hooks` exits 1, prints `REQUEST_INVALID: field=session hook interpreter` with that interpreter and the remedy `atm-bd install-hooks --force`, and changes no file.
- [ ] With the same entry, `atm-bd install-hooks --force` replaces it with the running interpreter.
- [ ] With an atm-bd entry whose interpreter no longer exists, `atm-bd install-hooks` replaces it without `--force`.
- [ ] With an atm-bd entry in the launcher form `<bin>/atm-bd session-start --harness <h>`, where `<bin>` is the running interpreter's bin directory, `atm-bd install-hooks` replaces it without `--force`.
- [ ] A file indented with 4 spaces keeps a 4-space indent, so the diff shows only the atm-bd entry.
- [ ] A settings file holding `~/.claude/scripts/session-start.py` and a hooks file holding `~/.codex/scripts/session-start.py` are byte-for-byte unchanged after `atm-bd install-hooks`, with no backup written.
- [ ] Run by an interpreter under the temp directory, or under a repo `.venv` in a git checkout, `atm-bd install-hooks` prints `REQUEST_INVALID: field=session hook interpreter` naming the temp directory or the git checkout, ends with the remedy ``Run `uv tool install atm-bd`, then `~/.local/bin/atm-bd install-hooks`.``, and writes no file.
- [ ] A `.git` in HOME or above it (a dotfiles repo) does not make an interpreter under HOME a git checkout.
- [ ] Every install test sets HOME to a temporary directory.
- [ ] When `bd list --json` fails, `atm-bd verify --phase <x>` prints `PHASE_BEADS_INVALID` with `bead=none`, the rule `bd list --json exits 0 and prints a JSON array`, and the cause.

### Dependencies

**Related:**

- REQ-ABD-0036
- REQ-ABD-0041

### Implementation Notes

Source: beads abd-1ua.99 and abd-1ua.106; ab-lead, 8 Dec 2026: "Only an explicit 'atm-bd install-hooks' may write them. It preserves every other entry and changes only atm-bd's own entry. It refuses, with a typed error plus remedy, when that entry points at another existing interpreter, unless --force. It prints the diff. Also: PHASE_BEADS_INVALID must name the bead and the rule broken."

The writer is `session_start/install.py`. An atm-bd entry is `<python> -m atm_bd session-start --harness <h>` or `<path>/atm-bd session-start --harness <h>`; its first word is the file compared. A file in the running interpreter's own bin directory (the interpreter itself or its `atm-bd` launcher) is the same install; any other existing file is another install. The file keeps its own JSON indent. A global session-start script is `~/.claude/scripts/session-start.py` or `~/.codex/scripts/session-start.py`; it is not atm-bd's entry, and a file that names one is skipped whole. The temp directories are `/tmp` and Python's temp directory (`$TMPDIR`), compared after resolving links, so `/private/tmp` counts; a git checkout is a directory below HOME (or outside it, below its ancestors) with a `.git`, from the interpreter's bin directory up, which covers a repo `.venv`; HOME and the directories above it are never looked at, so a dotfiles `~/.git` is not a checkout. The core's only bead check is that `bd list --json` exits 0 and prints a JSON array; it checks no single bead, so its error names `bead=none`.

### Related Documents

**Requirements:**

- REQ-ABD-0036
- REQ-ABD-0041
