"""Profile-neutral validation of the live phase dependency graph."""

from dataclasses import dataclass
from pathlib import Path


@dataclass
class PlanChecks:
    phase: str
    settings: dict
    beads: list[dict]
    branch: str
    reviewers: list[str]
    graph: dict
    stage: str
    repo: Path
    plan: str
    index: list[dict]
    index_errors: list[str]
    reviewer_error: str = ""


def check_graph(c: PlanChecks) -> list[str]:
    root = c.settings.get("root")
    by_id = {b.get("id"): b for b in c.beads if isinstance(b, dict) and isinstance(b.get("id"), str)}
    if not isinstance(root, str) or root not in by_id:
        return ["root must name an existing phase bead"]
    issues = []
    for bead in c.beads:
        if not isinstance(bead, dict) or not isinstance(bead.get("id"), str):
            return ["invalid bead record: id is required"]
        if f"stage:{c.stage}" in (bead.get("labels") or []) and bead.get("parent") != root:
            issues.append(f"{bead['id']}: container is not a child of {root}")
        for dependency in bead.get("dependencies") or []:
            if dependency.get("type", dependency.get("dependency_type")) != "blocks":
                continue
            target = dependency.get("depends_on_id") or dependency.get("id")
            if target not in by_id and not str(target).startswith("external:"):
                issues.append(f"{bead['id']}: unknown blocker {target}")
    edges = {node["id"]: [] for node in c.graph["nodes"]}
    for edge in c.graph["edges"]:
        if edge["type"] == "blocks":
            edges[edge["from"]].append(edge["to"])
    visited, active = set(), set()

    def visit(node):
        if node in active:
            return True
        if node in visited:
            return False
        active.add(node)
        cycle = any(visit(target) for target in edges.get(node, []))
        active.remove(node)
        visited.add(node)
        return cycle

    if any(visit(node) for node in edges):
        issues.append("phase dependency graph contains a cycle")
    return issues


def graph_warnings(phase: str, settings: dict, beads: list[dict], stage: str = "sprint") -> list[str]:
    """Report suspicious but non-blocking plan state."""
    label = f"phase-{phase}"
    warnings = []
    for bead in beads:
        if not isinstance(bead, dict) or label not in (bead.get("labels") or []):
            continue
        if bead.get("id") != settings.get("root") and not bead.get("parent") and bead.get("issue_type") != "epic":
            warnings.append(f"{bead.get('id')}: non-epic top-level bead")
        if f"stage:{stage}" in (bead.get("labels") or []) and bead.get("assignee"):
            warnings.append(f"{bead.get('id')}: planned container has an assignee")
    return warnings


def check_index(c: PlanChecks, kind: int) -> list[str]:
    """Check planned containers and dependencies against the live projection."""
    if kind == 1:
        return c.index_errors
    if c.index_errors:
        return []
    planned = {row["sprint"]: set(row.get("depends_on", [])) for row in c.index}
    live = {row["sprint"]: set(row.get("depends_on", [])) for row in c.graph["index"]}
    if kind == 2:
        differences = planned.keys() - live.keys()
    elif kind == 3:
        differences = live.keys() - planned.keys()
    else:
        differences = {name for name in planned.keys() & live.keys() if planned[name] != live[name]}
    return [
        f"{c.plan}: index differs from live beads ({kind}: {name}); run atm-bd plan-export"
        for name in sorted(differences)
    ]
