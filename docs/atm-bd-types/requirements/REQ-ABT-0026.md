# Requirement: atm-bd-types send and re-issue hook actions

**Status:** Draft  
**Version:** 0.1.0  
**Created:** 2026-12-07  
**Last Updated:** 2026-12-07  
**Owner:** Rand Lee  

---

## REQ-ABT-0026: atm-bd-types send and re-issue hook actions

**Status:** Draft  

### Requirement Statement

**MUST statements:**

- HookAction.send(to, message) in atm-bd-types MUST return an atm-action whose command is "send".
- atm-bd-types MUST provide a HookAction builder that returns an atm-action re-issuing the original command of a task.start or task.assign HookRequest.

### Rationale

Hooks and cron should return atm commands as JSON (Rand, 7 Dec 2026). atm-core already accepts a handled reply whose atm-action list holds send, task.start, task.assign, task.close and cron.trigger entries, but HookAction offers only close, close_original and cron_trigger. Without a send builder and a builder that re-issues the original task.start or task.assign, a hook that must warn an agent runs atm send itself, a side effect inside the hook. With both builders a hook can reply handled with [send, original]: the warning is delivered and the original command still runs.

### Success Criteria

**Acceptance Criteria:**

- [ ] Verify that the JSON of HookAction.send("a@t", "m") is an atm-action with command "send" that atm-core's hook reply parser accepts as HookActionCommand::Send.
- [ ] Verify that, for a task.start HookRequest and for a task.assign HookRequest, the builder's atm-action has the request's original command and arguments and atm-core's hook reply parser accepts it.

### Implementation Notes

Source: Rand, 7 Dec 2026, verbatim: "hooks and cron should be returning atm commands as json"; approved. The re-issue builder is the task.start / task.assign counterpart of HookAction.close_original. The hook-side obligation (reply handled [send, original] with no subprocess) is recorded in hexide's ADR-HXB-0003.