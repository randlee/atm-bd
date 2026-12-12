"""Build and export the live phase graph and its console index."""

import html
import json
import subprocess
from pathlib import Path


def build_graph(root: str, stage: str, beads: list[dict]) -> dict:
    """Project parent-child and blocking edges from one live bead snapshot."""
    by_id = {row["id"]: row for row in beads if isinstance(row, dict) and isinstance(row.get("id"), str)}
    if root not in by_id:
        raise ValueError(f"phase root {root} is missing")
    parent = {key: row.get("parent") for key, row in by_id.items()}
    inside = {root}
    while True:
        children = {key for key, value in parent.items() if value in inside} - inside
        if not children:
            break
        inside.update(children)
    containers = {
        key: row for key, row in by_id.items() if key in inside and f"stage:{stage}" in (row.get("labels") or [])
    }
    names = {}
    for key, row in containers.items():
        metadata = row.get("metadata") or {}
        name = metadata.get(stage) or metadata.get("sprint")
        if not isinstance(name, str) or not name:
            raise ValueError(f"{key}: metadata.{stage} is required for the index")
        if name in names.values():
            raise ValueError(f"duplicate container name {name}")
        names[key] = name
    edges = []
    for key in sorted(inside):
        if parent.get(key) in inside:
            edges.append({"from": key, "to": parent[key], "type": "parent-child"})
        for dep in by_id[key].get("dependencies") or []:
            if dep.get("type", dep.get("dependency_type")) == "blocks":
                target = dep.get("depends_on_id") or dep.get("id")
                if isinstance(target, str) and target:
                    edges.append({"from": key, "to": target, "type": "blocks"})

    def owner(node):
        seen = set()
        while node not in containers and node in parent and node not in seen:
            seen.add(node)
            node = parent[node]
        return node if node in containers else None

    deps = {key: set() for key in containers}
    for edge in edges:
        if edge["type"] == "blocks":
            dependent, predecessor = owner(edge["from"]), owner(edge["to"])
            if dependent and predecessor and dependent != predecessor:
                deps[dependent].add(names[predecessor])
    index = [
        {"sprint": names[key], "depends_on": sorted(deps[key])}
        for key in sorted(containers, key=lambda key: names[key])
    ]
    node_ids = inside | {edge["to"] for edge in edges}
    nodes = [{"id": key, "title": by_id.get(key, {}).get("title", key)} for key in sorted(node_ids)]
    return {
        "root": root,
        "nodes": nodes,
        "edges": edges,
        "index": index,
        "containers": {name: key for key, name in names.items()},
    }


def index_text(graph: dict) -> str:
    return "".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n" for row in graph["index"])


def dag_html(graph: dict) -> str:
    """Render a self-contained SVG with parent and blocking edges."""
    positions = {node["id"]: 35 + index * 55 for index, node in enumerate(graph["nodes"])}
    lines = []
    for edge in graph["edges"]:
        y1, y2 = positions[edge["from"]], positions[edge["to"]]
        color = "#b42318" if edge["type"] == "blocks" else "#667085"
        lines.append(
            f'<path d="M 180 {y1} C 20 {y1}, 20 {y2}, 180 {y2}" fill="none" stroke="{color}" marker-end="url(#arrow)"/>'
        )
    nodes = []
    for node in graph["nodes"]:
        y = positions[node["id"]]
        label = html.escape(f"{node['id']} · {node['title']}")
        nodes.append(
            f'<g><rect x="180" y="{y - 17}" width="760" height="34" rx="5" fill="#f2f4f7" stroke="#667085"/><text x="190" y="{y + 5}">{label}</text></g>'
        )
    height = max(80, len(positions) * 55 + 30)
    svg = "".join(lines + nodes)
    return (
        f'<!doctype html><html lang="en"><meta charset="utf-8"><title>Phase DAG</title>'
        f"<h1>Phase DAG: {html.escape(graph['root'])}</h1><p>Gray: parent. Red: blocks.</p>"
        f'<svg xmlns="http://www.w3.org/2000/svg" width="960" height="{height}" role="img" aria-label="Phase dependency graph">'
        f'<defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">'
        f'<path d="M0 0 L8 4 L0 8 z" fill="#667085"/></marker></defs>{svg}</svg></html>\n'
    )


def export_graph(repo: Path, phase: str, plan: str, graph: dict) -> tuple[Path, Path]:
    """Write the deterministic console index and phase DAG under the repository."""
    index = (repo / plan).resolve()
    expected = (repo / "plans" / f"phase-{phase}" / f"phase-{phase}.jsonl").resolve()
    if index != expected or not index.is_relative_to(repo.resolve()):
        raise ValueError(f"plan must be plans/phase-{phase}/phase-{phase}.jsonl")
    suffix = f"-phase-{phase}"
    root = graph["root"]
    if not root.endswith(suffix) or len(root) <= len(suffix):
        raise ValueError(f"root must be <prefix>{suffix} for the console")
    prefix = root[: -len(suffix)]
    if any(bead != f"{prefix}-{name}" for name, bead in graph["containers"].items()):
        raise ValueError("container IDs must match the console's <prefix>-<sprint> convention")
    index.parent.mkdir(parents=True, exist_ok=True)
    index.write_text(index_text(graph), encoding="utf-8")
    dag = index.with_name(f"phase-{phase}-dag.html")
    dag.write_text(dag_html(graph), encoding="utf-8")
    return index, dag


def read_index(repo: Path, plan: str, branch: str | None = None) -> tuple[list[dict], list[str]]:
    """Compare a console index semantically with the live graph."""
    path = (repo / plan).resolve()
    if not path.is_relative_to(repo.resolve()):
        return [], ["plan index must stay inside the repository"]
    try:
        if branch:
            result = subprocess.run(
                ["git", "show", f"{branch}:{plan}"], cwd=repo, capture_output=True, text=True, check=True
            )
            content = result.stdout
        else:
            content = path.read_text(encoding="utf-8")
        rows = [json.loads(line) for line in content.splitlines() if line.strip()]
        if any(
            not isinstance(row, dict)
            or set(row) - {"sprint", "depends_on"}
            or not isinstance(row.get("sprint"), str)
            or not isinstance(row.get("depends_on", []), list)
            or any(not isinstance(dep, str) for dep in row.get("depends_on", []))
            for row in rows
        ):
            raise ValueError("expected sprint and optional depends_on list")
        names = [row["sprint"] for row in rows]
        if len(set(names)) != len(names) or any(dep not in names for row in rows for dep in row.get("depends_on", [])):
            raise ValueError("duplicate sprint or unknown dependency")
        return rows, []
    except (OSError, ValueError, TypeError, subprocess.SubprocessError) as error:
        return [], [f"cannot read plan index {plan}: {error}"]


def compare_index(repo: Path, plan: str, graph: dict, branch: str | None = None) -> list[str]:
    rows, errors = read_index(repo, plan, branch)
    actual = sorted((row["sprint"], sorted(row.get("depends_on", []))) for row in rows)
    expected = sorted((row["sprint"], row["depends_on"]) for row in graph["index"])
    return errors or ([] if actual == expected else [f"{plan}: index differs from live beads; run atm-bd plan-export"])
