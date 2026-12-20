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


def check_model(c: PlanChecks) -> list[str]:
    phase, settings, beads, graph = c.phase, c.settings, c.beads, c.graph
    root = settings.get("root")
    by_id = {b.get("id"): b for b in beads if isinstance(b, dict) and isinstance(b.get("id"), str)}
    if not isinstance(root, str) or root not in by_id:
        return ["root must name an existing phase bead"]
    issues = []
    meta = by_id[root].get("metadata") or {}
    if meta.get("phase") != phase:
        issues.append(f"{root}: bead phase does not match phase file")
    phase_label = f"phase-{phase}"
    relevant = [b for b in beads if isinstance(b, dict) and phase_label in (b.get("labels") or [])]
    stage = c.stage
    if not isinstance(stage, str) or not stage:
        return [*issues, "profile container_stage must be a nonempty string"]
    containers = [b for b in relevant if f"stage:{stage}" in (b.get("labels") or [])]
    for bead in containers:
        if bead.get("parent") != root:
            issues.append(f"{bead.get('id')}: container is not a child of {root}")
    for bead in relevant:
        current = bead.get("id")
        for dependency in bead.get("dependencies") or []:
            if dependency.get("type", dependency.get("dependency_type")) != "blocks":
                continue
            target = dependency.get("depends_on_id") or dependency.get("id")
            if target not in by_id and not str(target).startswith("external:"):
                issues.append(f"{current}: unknown blocker {target}")
    edges = {node["id"]: [] for node in graph["nodes"]}
    for edge in graph["edges"]:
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


def check_branch(c: PlanChecks) -> list[str]:
    root = c.settings.get("root")
    bead = next((b for b in c.beads if b.get("id") == root), {})
    if (bead.get("metadata") or {}).get("integration_branch") != c.branch:
        return [f"{root}: integration branch does not match phase file"]
    return []


def check_stack(c: PlanChecks) -> list[str]:
    root, branch = c.settings.get("root"), c.branch
    by_id = {b.get("id"): b for b in c.beads if isinstance(b, dict)}
    phase_bead, issues = by_id.get(root, {}), []
    stack = by_id.get(f"{root}.stack")
    if phase_bead.get("status") != "closed" and (
        not stack or stack.get("parent") != root or (stack.get("metadata") or {}).get("trunk") != branch
    ):
        issues.append(f"{root}: missing stack ledger with matching parent and trunk")
    return issues


def check_reviewers(c: PlanChecks) -> list[str]:
    if c.reviewer_error:
        return [c.reviewer_error]
    reviewers, issues = c.reviewers, []
    relevant = [b for b in c.beads if isinstance(b, dict) and f"phase-{c.phase}" in (b.get("labels") or [])]
    for bead in relevant:
        meta = bead.get("metadata") or {}
        if "stage:qa" not in (bead.get("labels") or []) or bead.get("status") == "closed":
            continue
        values = meta.get("reviewers_round1", [])
        if set(values) - set(reviewers):
            issues.append(f"{bead.get('id')}: reviewers_round1 contains identities not on the roster")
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
