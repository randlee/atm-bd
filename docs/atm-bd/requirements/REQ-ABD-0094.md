# Requirement: bd reads finish within the caller's deadline

**Status:** Approved  
**Version:** 1.0.0  
**Created:** 2026-12-22  
**Last Updated:** 2026-12-22  
**Owner:** Rand Lee  

---

## REQ-ABD-0094: bd reads finish within the caller's deadline

**Status:** Approved  

### Requirement Statement

Every bd call made by `atm-bd queues` is bounded by the caller's deadline, so queues returns by that deadline.

**MUST statements:**

- Each bd call that `atm-bd queues` runs MUST be given a time limit equal to the smaller of the time left before the deadline and the `--timeout` value, which is 30 seconds when `--timeout` is not given.
- A bd call that has no time left before the deadline MUST be reported as timed out without being run.
- When a bd call reaches its time limit, `atm-bd queues` MUST kill the process group of that bd call.

### Rationale

A hook has about 2.5 seconds and a cron tick 30 seconds, while `bd ready` commonly takes 20-30 seconds under load. The caller sets the deadline through `--timeout`, and each bd call gets only the time left, so two bd calls cannot together run past it. Killing the whole process group stops any child processes of bd, so the caller is not held waiting for them.

### Success Criteria

**Acceptance Criteria:**

- [ ] With a fake bd runner and a controlled clock, each bd call receives min(time left, `--timeout`) as its limit, and 30 s when `--timeout` is omitted.
- [ ] With the clock at or past the deadline, the bd call is not run and is reported as a timeout.
- [ ] A bd call that exceeds its limit has its process group killed and the command returns.

### Related Documents

docs/plans/phase-m/requirements.md, rules 4, 8, 9 and 17.