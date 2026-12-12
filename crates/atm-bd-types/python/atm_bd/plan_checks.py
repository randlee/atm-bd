"""Profile-neutral validation of the live phase dependency graph."""


def check_graph(phase: str, settings: dict, beads: list[dict], branch: str, reviewers=(), *, graph=None) -> list[str]:
    """Check the root, stack, container graph, and profile-declared QA reviewers."""
    root = settings.get("root")
    by_id = {b.get("id"): b for b in beads if isinstance(b, dict) and isinstance(b.get("id"), str)}
    if not isinstance(root, str) or root not in by_id:
        return ["plugin.root must name an existing phase bead"]
    issues = []
    for bead in beads:
        if not isinstance(bead, dict) or not isinstance(bead.get("id"), str):
            return ["invalid bead record: id is required"]
        if not isinstance(bead.get("metadata") or {}, dict):
            return [f"{bead['id']}: metadata must be an object"]
        if not isinstance(bead.get("labels") or [], list) or not isinstance(bead.get("dependencies") or [], list):
            return [f"{bead['id']}: labels and dependencies must be lists"]
        if any(not isinstance(dep, dict) for dep in bead.get("dependencies") or []):
            return [f"{bead['id']}: dependency must be an object"]
    phase_bead = by_id[root]
    meta = phase_bead.get("metadata") or {}
    if meta.get("phase") != phase:
        issues.append(f"{root}: bead phase does not match phase file")
    if not branch or meta.get("integration_branch") != branch:
        issues.append(f"{root}: integration branch does not match phase file")
    stack = by_id.get(f"{root}.stack")
    if phase_bead.get("status") != "closed" and (
        not stack or stack.get("parent") != root or (stack.get("metadata") or {}).get("trunk") != branch
    ):
        issues.append(f"{root}: missing stack ledger with matching parent and trunk")
    elif stack and stack.get("status") != "closed":
        ledger = stack.get("metadata") or {}
        if "stack_number" not in ledger or not isinstance(ledger.get("layers"), list):
            issues.append(f"{stack['id']}: stack_number and layers are required")
    phase_label = f"phase-{phase}"
    relevant = [b for b in beads if isinstance(b, dict) and phase_label in (b.get("labels") or [])]
    stage = settings.get("container_stage", "sprint")
    if not isinstance(stage, str) or not stage:
        return [*issues, "plugin.container_stage must be a nonempty string"]
    containers = [b for b in relevant if f"stage:{stage}" in (b.get("labels") or [])]
    for bead in containers:
        if bead.get("parent") != root:
            issues.append(f"{bead.get('id')}: container is not a child of {root}")
        if bead.get("status") != "closed":
            data = bead.get("metadata") or {}
            for key in ("branch", "worktree", "pr_target", "difficulty"):
                if not isinstance(data.get(key), str) or not data[key]:
                    issues.append(f"{bead.get('id')}: metadata.{key} is required")
            for key in ("requirements", "adrs"):
                if (
                    not isinstance(data.get(key), list)
                    or not data[key]
                    or any(not isinstance(v, str) or not v for v in data[key])
                ):
                    issues.append(f"{bead.get('id')}: metadata.{key} must be a nonempty string list")
            for key in ("description", "acceptance_criteria"):
                if not isinstance(bead.get(key), str) or not bead[key]:
                    issues.append(f"{bead.get('id')}: {key} is required")
    edges = {}
    for bead in relevant:
        current = bead.get("id")
        deps = bead.get("dependencies") or []
        targets = [
            d.get("depends_on_id") or d.get("id") for d in deps if d.get("type", d.get("dependency_type")) == "blocks"
        ]
        edges[current] = [target for target in targets if target in by_id]
        for target in targets:
            if target not in by_id and not str(target).startswith("external:"):
                issues.append(f"{current}: unknown blocker {target}")
    if graph is not None:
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
    for bead in relevant:
        meta = bead.get("metadata") or {}
        if "stage:qa" not in (bead.get("labels") or []) or bead.get("status") == "closed":
            continue
        if "reviewers_round1" not in meta and not settings.get("require_qa_reviewers", False):
            continue
        values = meta.get("reviewers_round1")
        if not isinstance(values, list) or not values or any(not isinstance(v, str) or not v for v in values):
            issues.append(f"{bead.get('id')}: reviewers_round1 must be a nonempty list")
        elif len(set(values)) != len(values) or set(values) - set(reviewers):
            issues.append(f"{bead.get('id')}: reviewers_round1 contains duplicates or unknown identities")
    return issues


def graph_warnings(phase: str, settings: dict, beads: list[dict]) -> list[str]:
    """Report suspicious but non-blocking plan state."""
    label = f"phase-{phase}"
    stage = settings.get("container_stage", "sprint")
    warnings = []
    for bead in beads:
        if not isinstance(bead, dict) or label not in (bead.get("labels") or []):
            continue
        if bead.get("id") != settings.get("root") and not bead.get("parent") and bead.get("issue_type") != "epic":
            warnings.append(f"{bead.get('id')}: non-epic top-level bead")
        if f"stage:{stage}" in (bead.get("labels") or []) and bead.get("assignee"):
            warnings.append(f"{bead.get('id')}: planned container has an assignee")
    return warnings
