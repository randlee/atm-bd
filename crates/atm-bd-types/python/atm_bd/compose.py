"""Invoke sc-compose for generic Beads graph operations."""

from __future__ import annotations

import json
import re
import string
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

from packaging.version import InvalidVersion, Version

Runner = Callable[[list[str], Path, int], tuple[int, str, str]]
_TIMEOUT = 120


class ComposeRefusal(RuntimeError):
    """A stable failure code and actionable explanation, including sc-compose codes."""

    def __init__(self, code: str, detail: str) -> None:
        self.code = code
        super().__init__(f"{code}: {detail}")


def _run(args: list[str], cwd: Path, timeout: int) -> tuple[int, str, str]:
    result = subprocess.run(args, cwd=cwd, timeout=timeout, text=True, capture_output=True, check=False)
    return result.returncode, result.stdout, result.stderr


def _require_version(repo: Path, runner: Runner) -> None:
    remedy = "Install sc-compose 1.9.0 or newer and retry."
    try:
        status, stdout, _stderr = runner(["sc-compose", "--version"], repo, _TIMEOUT)
        match = re.fullmatch(r"sc-compose\s+(\S+)\s*", stdout)
        if status or not match or Version(match.group(1)) < Version("1.9.0"):
            raise ComposeRefusal("COMPOSE_FAILED", f"sc-compose 1.9.0 or newer is required. {remedy}")
    except (OSError, subprocess.TimeoutExpired, TimeoutError, InvalidVersion) as error:
        raise ComposeRefusal("COMPOSE_FAILED", f"sc-compose 1.9.0 or newer is required. {remedy}") from error


def _template(repo: Path, request: dict[str, Any]) -> str:
    raw = request.get("template")
    if not isinstance(raw, (str, Path)):
        raise ComposeRefusal("COMPOSE_FAILED", "A repo-relative template is required. Provide a template and retry.")
    path = Path(raw)
    resolved = (repo / path).resolve()
    if path.is_absolute() or not resolved.is_relative_to(repo):
        raise ComposeRefusal(
            "COMPOSE_TEMPLATE_OUTSIDE_REPO",
            f"Template {raw} is outside {repo}. Choose a repo-relative template and retry.",
        )
    return str(resolved.relative_to(repo))


def _stem(request: dict[str, Any], template: str) -> str:
    values = [str(request.get(key) or "") for key in ("parent", "ref", "formula_name")]
    stem = ".".join(value for value in values if value) or Path(template).stem
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", stem).strip(".") or "compose"


def _outcome_code(value: object) -> str | None:
    if isinstance(value, dict):
        code = value.get("code")
        if isinstance(code, str) and code:
            return code
        for child in value.values():
            result = _outcome_code(child)
            if result:
                return result
    return None


def _graph(status: int, stdout: str, stderr: str, request_path: Path) -> dict[str, Any]:
    try:
        receipt = json.loads(stdout)
        payload = receipt["payload"]
        if not isinstance(payload, dict):
            raise TypeError("payload is not an object")
    except (ValueError, KeyError, TypeError) as error:
        raise ComposeRefusal(
            "COMPOSE_FAILED",
            f"No usable receipt (exit {status}): {stderr.strip()}; request {request_path}. Inspect the request and retry.",
        ) from error
    if status or payload.get("outcome") != "succeeded":
        error = payload.get("error")
        if not isinstance(error, dict):
            error = {}
        diagnostics = receipt.get("diagnostics", []) if isinstance(receipt, dict) else []
        first = (
            diagnostics[0] if isinstance(diagnostics, list) and diagnostics and isinstance(diagnostics[0], dict) else {}
        )
        code = error.get("code") or _outcome_code(payload.get("outcome")) or first.get("code") or "COMPOSE_FAILED"
        stages = payload.get("stages")
        failed = (
            [stage for stage in stages if isinstance(stage, dict) and stage.get("outcome") != "succeeded"]
            if isinstance(stages, list)
            else []
        )
        excerpt = failed[-1].get("stderr_excerpt", "") if failed else ""
        detail = (
            error.get("message") or excerpt or first.get("message") or stderr.strip() or "sc-compose did not succeed"
        )
        raise ComposeRefusal(
            str(code),
            f"sc-compose failed (exit {status}): {detail}; request {request_path}. Inspect the request and retry.",
        )
    graph = payload.get("graph")
    if (
        not isinstance(graph, dict)
        or not isinstance(graph.get("ids"), dict)
        or not isinstance(graph.get("nodes"), list)
        or not isinstance(graph.get("edges"), list)
    ):
        raise ComposeRefusal(
            "COMPOSE_FAILED",
            f"Successful receipt has no complete graph; request {request_path}. Inspect the receipt and retry.",
        )
    return graph


def compose(
    op: str, request: dict[str, Any], repo: Path, *, preview: bool = False, runner: Runner | None = None
) -> dict[str, Any]:
    """Run a Beads graph operation and return the graph from its saved receipt."""
    repo = Path(repo).resolve()
    if op not in {"pour", "attach", "repour"} or (preview and op == "repour"):
        raise ComposeRefusal(
            "COMPOSE_FAILED", "Choose pour or attach for preview, or pour, attach, or repour for execution."
        )
    template = _template(repo, request)
    run = runner or _run
    _require_version(repo, run)
    out = repo / ".atm-bd" / "pour"
    out.mkdir(parents=True, exist_ok=True)
    ignore = out / ".gitignore"
    if not ignore.exists():
        ignore.write_text("*\n", encoding="utf-8")
    stem = _stem(request, template)
    operation = f"preview_{op}" if preview else op
    document = {
        **request,
        "schema": "sc-compose/beads/v1",
        "operation": operation,
        "working_directory": str(repo),
        "template": template,
    }
    document.setdefault("rendered_formula", str(out / f"{stem}.formula.toml"))
    if isinstance(document["rendered_formula"], Path):
        document["rendered_formula"] = str(document["rendered_formula"])
    if preview:
        document.pop("pour_authorization", None)
    else:
        document["pour_authorization"] = "CreatePersistentBeads"
    path = out / f"{stem}.request.json"
    path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    command = ["sc-compose", "bead", operation.replace("_", "-"), "--request", str(path), "--json"]
    try:
        status, stdout, stderr = run(command, repo, _TIMEOUT)
    except (subprocess.TimeoutExpired, TimeoutError) as error:
        raise ComposeRefusal(
            "COMPOSE_TIMEOUT",
            f"sc-compose timed out after {_TIMEOUT} seconds; request {path}. Inspect partial beads before retrying.",
        ) from error
    except OSError as error:
        raise ComposeRefusal(
            "COMPOSE_FAILED",
            f"Could not run sc-compose: {error}; request {path}. Install sc-compose 1.9.0 or newer and retry.",
        ) from error
    (out / f"{stem}.{operation.replace('_', '-')}.receipt.json").write_text(stdout, encoding="utf-8")
    return _graph(status, stdout, stderr, path)


class _Scope(dict[str, object]):
    def __getattr__(self, name: str) -> object:
        try:
            return self[name]
        except KeyError as error:
            raise AttributeError(name) from error


def relations(sidecar: Path, variables: dict[str, Any]) -> list[dict[str, str]]:
    """Expand relation rules with per-item iteration and stable deduplication."""
    document = json.loads(Path(sidecar).read_text(encoding="utf-8"))
    option = variables.get("option", variables.get("edge_option"))
    selected = document.get("options", {}).get(option, {}) if option else {}
    rules = [*selected.get("relations", []), *document.get("relations", [])]
    scope = _Scope({key: value for key, value in variables.items() if not isinstance(value, list)})
    result: list[dict[str, str]] = []
    for rule in rules:
        each = rule.get("each")
        values = variables.get(each, []) if each is not None else [None]
        if not isinstance(values, list) or (each is not None and any(not isinstance(value, str) for value in values)):
            raise ComposeRefusal(
                "COMPOSE_FAILED",
                f"Relation variable {each} must be a list of strings. Fix the sidecar variables and retry.",
            )
        for value in values:
            try:
                relation = {
                    key: string.Formatter().vformat(rule[key], (), {"vars": scope, "each": value})
                    for key in ("from", "to", "type")
                }
            except (KeyError, AttributeError, IndexError, ValueError) as error:
                raise ComposeRefusal(
                    "COMPOSE_FAILED", f"Cannot expand relation: {error}. Fix the sidecar variables and retry."
                ) from error
            if relation not in result:
                result.append(relation)
    return result
