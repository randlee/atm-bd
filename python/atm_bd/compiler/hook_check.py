"""Run fixed hook-spec inputs and describe mismatches as Graphviz DOT."""

import json
from collections.abc import Callable
from typing import TypedDict
from unittest.mock import patch


class SpecRefusal(ValueError):
    """A rejected spec or unsafe adapter, with a stable code and remedy."""

    def __init__(self, code: str, remedy: str):
        self.code, self.remedy = code, remedy
        super().__init__(f"{code}: {remedy}")


def _blocked(*args, **kwargs):
    raise SpecRefusal("ADAPTER_COMMAND", "Supply controlled command reads in the adapter.")


Scenario = dict[str, str]


class Result(TypedDict):
    edge: str
    expected: str
    actual: str
    ok: bool


def edges(spec: dict) -> list[dict]:
    return [edge for node in spec["decisions"] for edge in node["edges"]]


def _outcome(spec: dict, edge: dict) -> dict:
    nodes = {node["id"]: node for node in spec["decisions"]}
    target, seen = edge["to"], set()
    while target in nodes:
        if target in seen:
            raise SpecRefusal("SPEC_CYCLE", f"Remove the baseline cycle at {target}.")
        seen.add(target)
        target = next(e for e in nodes[target]["edges"] if e.get("baseline"))["to"]
    if target not in spec["outcomes"]:
        raise SpecRefusal("SPEC_TARGET", f"Declare decision or outcome {target}.")
    return spec["outcomes"][target]


def expected(spec: dict, edge: dict) -> str:
    return _outcome(spec, edge)["result"]


def _scenario(spec: dict, edge: dict) -> Scenario:
    nodes = {node["id"]: node for node in spec["decisions"]}
    owner = next(n["id"] for n in nodes.values() if edge in n["edges"])

    def path(node, seen):
        if node == owner:
            return []
        if node not in nodes or node in seen:
            return None
        for branch in sorted(nodes[node]["edges"], key=lambda e: not e.get("baseline")):
            tail = path(branch["to"], seen | {node})
            if tail is not None:
                return [branch, *tail]
        return None

    ancestors = path(spec["start"], set())
    if ancestors is None:
        raise SpecRefusal("SPEC_UNREACHABLE", f"Connect decision {owner} to the start.")
    scenario = dict(spec["baseline"])
    given = {}
    for branch in [*ancestors, edge]:
        for key, value in branch.get("given", {}).items():
            if key in given and given[key] != value:
                raise SpecRefusal("SPEC_CONFLICT", f"Use one value for {key} on this walk.")
            given[key] = value
        scenario.update(branch.get("given", {}))
    return scenario


def check(spec: dict, run: Callable[[Scenario], dict]) -> list[Result]:
    """Run in-memory specs; profile adapters resolve paths inside their profile root."""
    results = []
    for edge in edges(spec):
        goal = "valid spec"
        try:
            for values in [
                spec["baseline"],
                *(e.get("given", {}) for e in edges(spec)),
            ]:
                for key, value in values.items():
                    if key not in spec["inputs"] or value not in spec["inputs"][key]["values"]:
                        raise SpecRefusal("SPEC_VALUE", f"Declare input {key} value {value}.")
            outcome = _outcome(spec, edge)
            goal = expected(spec, edge)
            scenario = _scenario(spec, edge)
            with patch("subprocess.Popen", _blocked), patch("os.system", _blocked):
                reply = run(scenario)
            actual = reply.get("result", "missing result")
            error = outcome.get("error")
            observed = reply.get("error")
            actions = reply.get("actions")
            ok = actual == goal
            if error:
                ok &= observed == error
            if "actions" in outcome:
                ok &= actions == outcome["actions"]
            if not ok and actual == goal:
                actual = json.dumps(reply, sort_keys=True)
        except (Exception, SystemExit) as error:  # noqa: BLE001 - report adapter failures as edge mismatches
            actual, ok = f"{type(error).__name__}: {error}", False
        results.append(Result(edge=edge["id"], expected=goal, actual=actual, ok=ok))
    return results


def dot(spec: dict, results: list[Result]) -> str:
    statuses = {result["edge"]: result for result in results}
    quote = json.dumps
    lines = ["digraph hook {", f"  label={quote(spec['hook'])};"]
    lines += [f"  {quote(n['id'])} [label={quote(n['ask'])}];" for n in spec["decisions"]]
    lines += [f"  {quote(k)} [shape=box, label={quote(k + ': ' + v['result'])}];" for k, v in spec["outcomes"].items()]
    lines.append(f"  start [shape=point];\n  start -> {quote(spec['start'])};")
    for node in spec["decisions"]:
        for edge in node["edges"]:
            result = statuses[edge["id"]]
            attrs = f"id={quote(edge['id'])}, label={quote(str(edge.get('when', edge['id'])))}"
            if not result["ok"]:
                detail = f"expected {result['expected']}; actual {result['actual']}"
                attrs += f", color=red, tooltip={quote(detail)}"
            lines.append(f"  {quote(node['id'])} -> {quote(edge['to'])} [{attrs}];")
    return "\n".join([*lines, "}", ""])
