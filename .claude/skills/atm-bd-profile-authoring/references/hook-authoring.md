# Shared hook doctor protocol

Call `atm_bd.hook_protocol.answer_doctor(request)` first in each hook's main,
before profile checks, version lookups or other work. Pass the raw JSON request
or its parsed mapping. For a doctor request it returns the ATM protocol reply
`{"success": true, "message": "ok", "findings": []}`; for other requests it
returns `None`, so normal hook handling can continue.

Return the reply promptly, within the hook's configured ATM deadline. A hook
that does not reply before its deadline is reported as `ATM_HOOK_TIMEOUT`.
The doctor path must not perform `bd` queries or other profile validation.

The `atm-bd-lite` launcher already calls this entry point in its shared
bootstrap. A profile whose hooks do not otherwise import `atm_bd` must import
and call this entry point from each hook that ATM may probe.
