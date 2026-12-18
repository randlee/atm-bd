# Requirement: Lite task.close follows H8

**Status:** Deprecated
**Version:** 0.3.0
**Created:** 2026-12-05
**Last Updated:** 2026-12-17
**Owner:** Rand Lee

## REQ-ABL-0033: Lite task.close follows H8

### Requirement Statement

Deprecated 2026-12-10 by Rand Lee's ruling (relayed by the coordinator): records describe the one implementation that compiles, and no code is written to match old records. The compiled lite close hook runs no bd ready and no atm task assign and answers a closed bead's close with the close-and-trigger answer; its kept rules are REQ-ABL-0034 (bd failures refused with CACHE_UNAVAILABLE), REQ-ABL-0036 (closed check) and REQ-ABL-0038 (no assignment). The statements below are kept for history.

**MUST statements:**

- For a `task.close` call in an `atm-bd-lite` phase, the hook MUST verify the task bead's status with `bd show`, except on a certified close (REQ-ABD-0085).
- If the task bead is not closed, the hook MUST refuse the close.
- If `bd show` fails for an existing bead, the hook MUST return a refusal containing `CACHE_UNAVAILABLE`.
- If `bd show` fails for an existing bead, the hook MUST tell the caller to retry the close hook.
- If `bd show` times out for an existing bead, the hook MUST return a refusal containing `CACHE_UNAVAILABLE`.
- If `bd show` times out for an existing bead, the hook MUST tell the caller to retry the close hook.
- If `bd show` returns invalid JSON for an existing bead, the hook MUST return a refusal containing `CACHE_UNAVAILABLE`.
- If `bd show` returns invalid JSON for an existing bead, the hook MUST tell the caller to retry the close hook.
- If the task bead is closed, the hook MUST pass the close through.
- If the task bead is closed, the hook MUST check `bd ready`.
- The hook MUST select the eligible ready bead that appears earliest in the list returned by `bd ready`.
- If the list returned by `bd ready` contains no eligible ready bead, the hook MUST pass the close through.
- When an eligible ready bead exists, the hook MUST call `atm task assign <agent> --task-id <bead-id> <message>` for that bead.
- When the ready bead has a title, the hook MUST pass that title as the assignment message.
- When the ready bead has no title, the hook MUST pass `bead <bead-id>` as the assignment message.

**MUST NOT statements:**

- If the list returned by `bd ready` contains no eligible ready bead, the hook MUST NOT call `atm task assign`.
- If `bd ready` fails after the close is verified, the hook MUST NOT refuse the close.
- If `atm task assign` fails after the close is verified, the hook MUST NOT refuse the close.

### Rationale

The close hook's decision is limited to verifying the closed bead and making the next ready task available through ATM assignment.

### Success Criteria

- [ ] A completed close for a bead that `bd show` reports as not closed is refused with `BEAD_NOT_CLOSED` and the remedy to close the bead first.
- [ ] A `bd show` failure for an existing bead is refused with `CACHE_UNAVAILABLE` and tells the caller to retry the close hook.
- [ ] A `bd show` timeout for an existing bead is refused with `CACHE_UNAVAILABLE` and tells the caller to retry the close hook.
- [ ] Invalid JSON from `bd show` for an existing bead is refused with `CACHE_UNAVAILABLE` and tells the caller to retry the close hook.
- [ ] A completed close for a bead that `bd show` reports as closed passes through.
- [ ] After verifying the bead is closed, the hook calls `bd ready`.
- [ ] The hook assigns the eligible ready bead that appears earliest in the list returned by `bd ready`, skipping other candidates.
- [ ] If the list returned by `bd ready` contains no eligible ready bead, the hook passes the close through and does not call `atm task assign`.
- [ ] When an eligible ready bead exists, the hook calls `atm task assign <agent> --task-id <bead-id> <message>` for that bead.
- [ ] When the ready bead has a title, the hook passes that title as the assignment message.
- [ ] When the ready bead has no title, the hook passes `bead <bead-id>` as the assignment message.
- [ ] A failure of `bd ready` after the close is verified does not refuse the close.
- [ ] A failure of `atm task assign` after the close is verified does not refuse the close.

### Related Documents

- ANC-003
- REQ-ABL-0004
- REQ-ABD-0085

### Implementation Notes

Rand's H8 ruling, 2026-12-05 16:00 PT, relayed by ab-lead: verify bd closed (or reject); check bd ready; then `atm task assign <agent> --task-id <bead-id> <message>`, with the ready bead title as the message or `bead <bead-id>` when the title is absent. ab-lead 2026-12-06: select the eligible ready bead that appears earliest in the `bd ready` output; eligible means under the phase epic and assigned to the closing agent. If none exists, make no assignment and pass the close through. QA re-check: an unverified bd status refuses with a retry instruction; ready and assignment failures after closed verification let the close through.
