# task.close — `atm-bd-task-hook.py`

The script is a thin launcher for `atm_bd.hook.run`. Shared plumbing reads the request and bead, selects the phase from metadata `phase_bead` (falling back to the request phase), applies REQ-ABL-0020, and runs the shared dev/fix close flow in ADR-ABD-0003. Lite supplies only `verify_dev_evidence`.

For a dev/fix close with outcome `refused` or `cancelled`, the shared hook refuses with `BEAD_STILL_CLAIMED` only while the bead is `in_progress` or `hooked` and assigned to the caller. Every other give-back is accepted without changing the bead, then returns the original `task.close` followed by `cron.trigger` for the phase selected from `phase_bead` (or the request phase fallback).

For a completed dev/fix close, the hook checks, in order: typed fix evidence, the fixed SHA in the local repository, lite's single well-formed layer block, closed bead status, and a clear caller inbox. If every check passes, it returns the original `task.close` followed by `cron.trigger` for the phase selected from `phase_bead` (or the request phase fallback). The hook makes no writes, assigns no next bead, and does not fetch.

Lite's layer block is one fenced JSON object with exactly these keys: `layer` (positive integer), `base` (string), and `head` (40 lowercase hexadecimal characters). The shared flow does not compare these values with the stack ledger.

Non-dev/fix stages return not-applicable until a shared handler for that role is added. A bead read failure returns `CACHE_UNAVAILABLE`; a task id absent from this repository's bead database returns not-applicable.
