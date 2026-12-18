# Requirement: Validation of hook message variables

**Status:** Proposed  
**Version:** 1.2.0  
**Created:** 2026-12-17  
**Last Updated:** 2026-12-17  
**Owner:** atm-bd  

---

## REQ-ABD-0085: Validation of hook message variables

**Status:** Proposed  

### Requirement Statement

**MUST statements:**

- The message variables for every typed template MUST include `phase`.
- If `certify` in message variables is non-empty, it MUST equal `I certify bead <task_id> is closed`, where `<task_id>` is the id of the task that the hook request closes.
- When a non-empty `certify` differs from that text, atm-bd MUST return a typed refusal whose remedy gives the expected text.

**MUST NOT statements:**

- On a certified close, atm-bd MUST NOT call bd.

### Rationale

The template carries the phase used to select a profile. An empty or absent `certify` is a plain close. A certified close skips only the bd call; the close's existing evidence check still runs. One optional `certify` variable replaces the earlier nested self-certification object: its task id, state, commit, pull request, reason and time fields were redundant, because the task id comes from the hook request, the state is constant, the commit is in the close's own evidence, the pull request is unused, the reason is always the timeout and the message carries its timestamp (SelfCertify revision 4, signed 2026-12-17). The text certifies that the agent closed the bead: it covers an agent forgetting `bd close`, which leaves downstream work blocked. Templates render the real id with `{{ task_id }}`, never a literal placeholder (Rand, 2026-12-17 21:24-21:26 PT).

### Success Criteria

**Acceptance Criteria:**

- [ ] A typed template without `phase` fails validation.
- [ ] A close with an empty `certify` is accepted as a plain close.
- [ ] A close of task T-1 with `certify` = `I certify bead T-1 is closed` is accepted with no bd call, and its evidence check runs.
- [ ] A close of task T-1 with `certify` = `I certify bead T-2 is closed` gets a typed refusal whose remedy gives `I certify bead T-1 is closed`.
- [ ] A close with `certify` = `done` gets a typed refusal.
