"""ATM hook module rules, from atm-core daemon bootstrap hook_runner.rs."""

import ast

# Source: https://github.com/randlee/atm-core/blob/develop/crates/atm-daemon-bootstrap/src/hook_runner.rs
ATM_HOOK_MODULE_CONTRACT = {"timeouts": {"hook": {"TIMEOUT_MS": 2500}, "cron": {"CRON_TIMEOUT_MS": 30000}}}


def timeout_issues(module, kind):
    declarations = {}
    for node in ast.parse(module.read_text()).body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
                if isinstance(target, ast.Name):
                    declarations.setdefault(target.id, []).append(node.value)
    rules = ATM_HOOK_MODULE_CONTRACT["timeouts"]["hook"] | (
        ATM_HOOK_MODULE_CONTRACT["timeouts"]["cron"] if kind == "cron" else {}
    )
    return [
        name
        for name in rules
        if len(declarations.get(name, [])) != 1
        or not isinstance(declarations[name][0], ast.Constant)
        or type(declarations[name][0].value) is not int
    ]
