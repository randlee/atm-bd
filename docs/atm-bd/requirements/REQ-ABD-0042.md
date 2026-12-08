# Requirement: Only an explicit atm-bd install-hooks writes the global session hooks

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-08  
**Last Updated:** 2026-12-08  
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
- A `PHASE_BEADS_INVALID` error about one bead MUST name that bead.
- When a `PHASE_BEADS_INVALID` error is about no single bead, it MUST name `none` as its bead.
- A `PHASE_BEADS_INVALID` error MUST name the rule that was broken.

**MUST NOT statements:**

- `atm-bd install <profile>` MUST NOT write a global session hook file.

### Rationale

Rand Lee, 8 Dec 2026 (via ab-lead): "You can't rewrite the global session hooks without very careful maintenance." On 7 Dec, installing a profile from develop rewrote all three files to point at the venv that ran the install, and ab-lead restored them from their backups. Other tools' entries live in the same files, so atm-bd edits its own entry in place and nothing else. An entry that points at another existing interpreter belongs to an install someone may still use, so replacing it needs `--force`.

### Success Criteria

**Acceptance Criteria:**

- [ ] With an isolated HOME, `atm-bd install <profile>` leaves all three files absent or byte-for-byte unchanged.
- [ ] With files that hold other entries, including a legacy `~/.claude/scripts/session-start.py` entry, `atm-bd install-hooks` leaves every other entry, and its position, unchanged, and adds or replaces only the atm-bd entry.
- [ ] `atm-bd install-hooks` prints a unified diff for each file it changes; a second run prints no diff and changes nothing.
- [ ] With an atm-bd entry whose interpreter is an existing file outside the running interpreter's bin directory, `atm-bd install-hooks` exits 1, prints `REQUEST_INVALID: field=session hook interpreter` with that interpreter and the remedy `atm-bd install-hooks --force`, and changes no file.
- [ ] With the same entry, `atm-bd install-hooks --force` replaces it with the running interpreter.
- [ ] With an atm-bd entry whose interpreter no longer exists, `atm-bd install-hooks` replaces it without `--force`.
- [ ] With an atm-bd entry in the launcher form `<bin>/atm-bd session-start --harness <h>`, where `<bin>` is the running interpreter's bin directory, `atm-bd install-hooks` replaces it without `--force`.
- [ ] A file indented with 4 spaces keeps a 4-space indent, so the diff shows only the atm-bd entry.
- [ ] When `bd list --json` fails, `atm-bd verify --phase <x>` prints `PHASE_BEADS_INVALID` with `bead=none`, the rule `bd list --json exits 0 and prints a JSON array`, and the cause.

### Dependencies

**Related:**

- REQ-ABD-0036
- REQ-ABD-0041

### Implementation Notes

Source: bead abd-1ua.99; ab-lead, 8 Dec 2026: "Only an explicit 'atm-bd install-hooks' may write them. It preserves every other entry and changes only atm-bd's own entry. It refuses, with a typed error plus remedy, when that entry points at another existing interpreter, unless --force. It prints the diff. Also: PHASE_BEADS_INVALID must name the bead and the rule broken."

The writer is `session_start/install.py`. An atm-bd entry is `<python> -m atm_bd session-start --harness <h>` or `<path>/atm-bd session-start --harness <h>`; its first word is the file compared. A file in the running interpreter's own bin directory (the interpreter itself or its `atm-bd` launcher) is the same install; any other existing file is another install. The file keeps its own JSON indent. The legacy `~/.<harness>/scripts/session-start.py` entries are not atm-bd's own entry, so they are kept. The core's only bead check is that `bd list --json` exits 0 and prints a JSON array; it checks no single bead, so its error names `bead=none`.

### Related Documents

**Requirements:**

- REQ-ABD-0036
- REQ-ABD-0041
