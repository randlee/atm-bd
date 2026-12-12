"""Expand relation rules from a formula's .relations.json sidecar."""

from __future__ import annotations

import json
import string
from pathlib import Path
from typing import Any


class ComposeRefusal(RuntimeError):
    """A stable failure code and actionable explanation, including sc-compose codes."""

    def __init__(self, code: str, detail: str) -> None:
        self.code = code
        super().__init__(f"{code}: {detail}")


class _Scope(dict[str, object]):
    def __getattr__(self, name: str) -> object:
        try:
            return self[name]
        except KeyError as error:
            raise AttributeError(name) from error


def _sidecar(sidecar: Path) -> dict[str, Any]:
    path = Path(sidecar)
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise ComposeRefusal(
            "COMPOSE_FAILED", f"Sidecar {path}: file not found. Restore the sidecar and retry."
        ) from error
    except json.JSONDecodeError as error:
        raise ComposeRefusal(
            "COMPOSE_FAILED",
            f"Sidecar {path}: invalid JSON at line {error.lineno}, column {error.colno}. Fix the sidecar and retry.",
        ) from error
    except (OSError, UnicodeError) as error:
        raise ComposeRefusal("COMPOSE_FAILED", f"Sidecar {path}: {error}. Fix the sidecar and retry.") from error
    if not isinstance(document, dict):
        raise ComposeRefusal("COMPOSE_FAILED", f"Sidecar {path}: expected a JSON object. Fix the sidecar and retry.")
    return document


def _rules(document: dict[str, Any], sidecar: Path, variables: dict[str, Any]) -> list[dict[str, Any]]:
    options = document.get("options", {})
    if not isinstance(options, dict) or any(not isinstance(key, str) for key in options):
        raise ComposeRefusal(
            "COMPOSE_FAILED", f"Sidecar {sidecar}: options must be an object. Fix the sidecar and retry."
        )
    selected = variables.get("option", document.get("default_option"))
    if (options and selected is None) or (
        selected is not None and (not isinstance(selected, str) or selected not in options)
    ):
        valid = ", ".join(sorted(options)) or "none"
        raise ComposeRefusal(
            "COMPOSE_FAILED",
            f"Sidecar {sidecar}: option {selected!r} is invalid; valid options: {valid}. pass vars option=<one of {valid}>",
        )
    choice = options[selected] if selected is not None else {}
    if not isinstance(choice, dict):
        raise ComposeRefusal(
            "COMPOSE_FAILED", f"Sidecar {sidecar}: option {selected!r} must be an object. Fix the sidecar and retry."
        )
    local = choice.get("relations", [])
    global_rules = document.get("relations", [])
    if not isinstance(local, list) or not isinstance(global_rules, list):
        raise ComposeRefusal(
            "COMPOSE_FAILED", f"Sidecar {sidecar}: relations must be arrays. Fix the sidecar and retry."
        )
    rules = [*local, *global_rules]
    for rule in rules:
        if not isinstance(rule, dict) or any(not isinstance(rule.get(key), str) for key in ("from", "to", "type")):
            raise ComposeRefusal(
                "COMPOSE_FAILED",
                f"Sidecar {sidecar}: every relation needs string from, to, and type. Fix the sidecar and retry.",
            )
        if "each" in rule and not isinstance(rule["each"], str):
            raise ComposeRefusal(
                "COMPOSE_FAILED", f"Sidecar {sidecar}: relation each must be a string. Fix the sidecar and retry."
            )
    return rules


# Workaround for randlee/sc-compose#1164 (tracked in atm-bd#226); delete when an sc-compose release expands relation rules.
def relations(sidecar: Path, variables: dict[str, Any]) -> list[dict[str, str]]:
    """Expand relation rules; variables['option'] selects an option or the sidecar default."""
    document = _sidecar(sidecar)
    rules = _rules(document, sidecar, variables)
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
