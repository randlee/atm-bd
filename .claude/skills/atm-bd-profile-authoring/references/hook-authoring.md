# Writing ATM task hooks

## Events and installation

ATM task hooks filter `task.assign`, `task.start`, and `task.close`; a cron
entry serves scheduled `cron.tick` and optional `cron.stop` calls. The
atm-bd-lite manifest declares its three task hooks and cron script in
`[hooks]` and `cron` (`plugins/atm-bd-lite/profile.toml:5-11`; ATM Task Hooks,
“Overview”; ATM Cron Schedules, “Module request and replies”). The Lite test
reads those declarations to enumerate its launcher fixtures
(`plugins/atm-bd-lite/tests/test_entry_failures.py:15-21`).

`atm-bd install` copies the profile skill into the repository's harness skill
directories (`crates/atm-bd-types/python/atm_bd/plugins.py:434-478,699`). A
profile's own start implementation supplies the script names it registers. For
atm-bd-lite, `HOOK_SCRIPTS` maps each task event to its launcher filename, and
`PhaseProfile.start` registers those launchers plus `atm-bd-cron.py`
(`crates/atm-bd-types/python/atm_bd_lite/__init__.py:14-18,91-96`). The base
`CoreProfile.start` instead looks for generic `<hook>.py` files and `cron.py`;
that naming applies when a profile uses the base implementation
(`crates/atm-bd-types/python/atm_bd/profile.py:104-113`). ATM stores each
registration's `module_path`, phase, cwd, timeout, and custom data; cwd is the
registered process working directory (ATM Task Hooks, “Configuring task hooks”
and “Registering and disabling”; ATM Cron Schedules, “Start, inspect, and stop
schedules”). Registrations are team-scoped; cwd is not a repository filter,
and ATM runs the module from its registered cwd (ATM Task Hooks, “Scope and
precedence”).

## Requests and replies

ATM starts the module with the hook name as an argument and sends one JSON
object on stdin. Task requests contain `schema_version`, `hook`, `team`,
`phase`, `caller`, `request`, and `custom`; the `request` fields depend on the
task event (ATM Task Hooks, “Usage” / “The request”). Cron requests carry
`cron.tick` or `cron.stop` and schedule data (ATM Cron Schedules, “Module
request and replies”).

Task hook replies are one JSON object: `pass-through`, `not-applicable`,
`handled` with `atm-action`, or `refused` with a message. ATM runs the original
task for `pass-through`, tries the next hook for `not-applicable`, executes
actions for `handled`, and blocks the command for `refused` (ATM Task Hooks,
“The reply”). A refusal should identify the typed error and remedy; the Lite
fallback emits `result: refused` with that message (for example,
`plugins/atm-bd-lite/scripts/atm_bd_refusal.py:8-17`). Cron tick uses the same
result forms; cron stop returns a `stop` boolean (ATM Cron Schedules, “Module
request and replies” and “Stop and lifecycle notices”).

## Deadlines and launcher

Declare one `TIMEOUT_MS` in each task hook module. ATM reads it when registering
the hook and enforces a maximum of 2,500 ms; the cron may declare
`CRON_TIMEOUT_MS`, which ATM caps at 30,000 ms (ATM Task Hooks, “The module”;
ATM Cron Schedules, “Start, inspect, and stop schedules”). The atm-bd-lite
launchers set those values to 2,500 ms and 30,000 ms respectively
(`plugins/atm-bd-lite/scripts/atm-bd-task-hook.py:7`;
`plugins/atm-bd-lite/scripts/atm-bd-cron.py:7`). Doctor uses the registered
module's deadline too. ATM's daemon enforces the configured cap, while the
task-hook chain also shares the command's request deadline; a late or missing
response is `ATM_HOOK_TIMEOUT` (ATM Task Hooks, “The module”, “Scope and
precedence”, “Doctor”, and “Errors”).

The atm-bd-lite entry scripts call `atm_bd_bootstrap.launch` and use the
refusal helper if launch fails (`plugins/atm-bd-lite/scripts/atm-bd-task-hook.py:9-19`,
`plugins/atm-bd-lite/scripts/atm_bd_refusal.py:8-17`). The launcher calls the
shared profile resolver, which reads the installed skill's version and finds
exactly one versioned environment with a matching profile entry point. It
executes that environment's interpreter in `--worker` mode
(`plugins/atm-bd-lite/scripts/atm_bd_bootstrap.py:72-88`;
`crates/atm-bd-types/python/atm_bd/skills/atm-beads/scripts/profile-python.py:11-51`).
The worker handles doctor requests before loading the implementation from the
selected wheel (`plugins/atm-bd-lite/scripts/atm_bd_bootstrap.py:25-49`; ATM
Task Hooks, “Platforms”).

## Doctor requests

Call the public `atm_bd.hook_protocol.answer_doctor(request)` first in a hook
or cron main. It returns `{"success": true, "message": "ok", "findings": []}`
for `hook: doctor`, and `None` for other requests (`crates/atm-bd-types/python/atm_bd/hook_protocol.py:6-14`). ATM requires `success` and `message`; findings are
optional and use the documented severity, code, message, and optional remedy
fields (ATM Task Hooks, “Doctor”). If the helper returns `None`, continue with
the ordinary event. atm-bd-lite already calls it in its worker before loading
the implementation (`plugins/atm-bd-lite/scripts/atm_bd_bootstrap.py:29-39`). A
profile whose hook scripts do not otherwise import `atm_bd` must import and
call this public entry point itself. If an atm-bd-lite launcher cannot start
the worker for a doctor request, its fallback replies with `success: false`, a
typed error message, and an empty findings list
(`plugins/atm-bd-lite/scripts/atm_bd_refusal.py:8-17`).

## Deterministic testing

Derive the test entries from `profile.toml`, pass a fixed doctor JSON request to
each launcher, and assert the exact reply; the atm-bd-lite test does this for
every declared hook and cron entry (`plugins/atm-bd-lite/tests/test_entry_failures.py:15-21,172-187`). Drive the request directly, without sleeps or
elapsed-time assertions; a missing or malformed reply is already an ATM hook
failure (ATM Task Hooks, “Doctor” and “Errors”).
