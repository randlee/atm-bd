"""ATM CLI operations for phase hook and cron registrations."""

from __future__ import annotations

import ast
import importlib.util
import json
import os
import subprocess
from pathlib import Path
from typing import Any


def _run(args: list[str], team: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["ATM_TEAM"] = team
    return subprocess.run(args, cwd=cwd, env=env, check=True, capture_output=True, text=True)


def _rows(kind: str, phase: str, team: str, cwd: Path) -> list[dict[str, Any]]:
    result = _run(["atm", kind, "list", "--phase", phase, "--json"], team, cwd)
    value = json.loads(result.stdout)
    if not isinstance(value, list) or any(not isinstance(row, dict) for row in value):
        raise ValueError(f"atm {kind} list did not return a JSON array")
    return value


def register_hook(team: str, phase: str, hook: str, module: str, timeout_ms: int, cwd: Path) -> None:
    module_path = _module_path(module)
    args = [
        "atm",
        "hook",
        "register",
        hook,
        "--module",
        str(module_path),
        "--phase",
        phase,
        "--cwd",
        str(cwd),
        "--json",
    ]
    try:
        _run(args, team, cwd)
    except subprocess.CalledProcessError:
        rows = _rows("hook", phase, team, cwd)
        if not any(
            row.get("team") == team
            and row.get("phase") == phase
            and row.get("hook") == hook
            and row.get("active") is True
            and row.get("module_path") == str(module_path)
            and row.get("cwd") == str(cwd.resolve())
            and row.get("timeout_ms") == timeout_ms
            for row in rows
        ):
            raise


def start_cron(team: str, phase: str, name: str, expression: str, module: str, stop: str, cwd: Path) -> None:
    module_path = _module_path(module)
    custom = json.dumps({"stop": stop}, separators=(",", ":"))
    args = [
        "atm",
        "cron",
        "start",
        name,
        "--cron",
        expression,
        "--module",
        str(module_path),
        "--phase",
        phase,
        "--until-hook",
        "--cwd",
        str(cwd),
        "--custom",
        custom,
    ]
    try:
        _run(args, team, cwd)
    except subprocess.CalledProcessError:
        rows = _rows("cron", phase, team, cwd)
        if not any(
            row.get("team") == team
            and row.get("phase") == phase
            and row.get("name") == name
            and row.get("active") is True
            and row.get("module_path") == str(module_path)
            and row.get("cwd") == str(cwd.resolve())
            and row.get("cron_expr") == expression
            and row.get("custom") == {"stop": stop}
            for row in rows
        ):
            raise


def register_phase(config: Any, cwd: Path) -> None:
    validate_phase(config)
    for hook in config.hooks:
        register_hook(
            config.team, config.phase, hook.name.name.lower().replace("_", "."), hook.module, hook.timeout_ms, cwd
        )
    for cron in config.cron:
        start_cron(config.team, config.phase, cron.name, cron.expression, cron.module, cron.stop, cwd)


def validate_phase(config: Any) -> None:
    """Resolve configured entry points and check the timeout contract before plugin start."""
    for hook in config.hooks:
        path = _module_path(hook.module)
        if _declared_timeout(path, ("TIMEOUT_MS",)) != hook.timeout_ms:
            raise ValueError(f"hook {hook.name.name} timeout_ms does not match {path} TIMEOUT_MS")
    for cron in config.cron:
        path = _module_path(cron.module)
        _declared_timeout(path, ("CRON_TIMEOUT_MS", "TIMEOUT_MS"))


def _module_path(module: str) -> Path:
    spec = importlib.util.find_spec(module)
    if spec is None or spec.origin is None:
        raise ModuleNotFoundError(f"configured module {module!r} could not be resolved")
    return Path(spec.origin).resolve()


def _declared_timeout(path: Path, names: tuple[str, ...]) -> int:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id in names for target in node.targets
            ):
                value = ast.literal_eval(node.value)
                if type(value) is int and value > 0:
                    return value
    except (OSError, SyntaxError, ValueError) as error:
        raise ValueError(f"cannot read timeout from configured module {path}: {error}") from error
    raise ValueError(f"configured module {path} must declare positive {' or '.join(names)}")


def disable_phase(team: str, phase: str, cwd: Path) -> None:
    _run(["atm", "hook", "disable", "--phase", phase], team, cwd)
    _run(["atm", "cron", "end", "--phase", phase], team, cwd)


def send_report(team: str, recipient: str, message: str, cwd: Path) -> None:
    _run(["atm", "send", "--team", team, recipient, message], team, cwd)
