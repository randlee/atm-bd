"""Static transaction discovery for profile sources."""

import ast
import re
import tomllib
from collections import defaultdict
from pathlib import Path


def compile_transactions(root: Path) -> dict:
    roles = tomllib.loads((root / "roles.toml").read_text())["roles"]
    role_of_file = {f: r for r, f in roles.items()}
    rel = lambda p: str(p.relative_to(root))
    E, issues = [], []

    def edge(a, rel_, b, ev):
        E.append({"from": a, "rel": rel_, "to": b, "ev": ev})

    def role_from_var(v):  # assignee variable -> role: the variable's last name segment must be a role
        v = re.sub(r"[{}\s]", "", v or "").split("|")[0]
        last = v.split(".")[-1]
        return next((c for c in (last, last.replace("_", "-")) if c in roles), None)

    def stage_of(labels):
        m = re.search(r"stage:(\{\{.*?\}\}|[\w-]+)", labels or "")
        if not m:
            return None
        d = re.search(r"default\(['\"]([\w-]+)['\"]\)", m.group(1))
        return d.group(1) if d else m.group(1)

    # formula steps: formula PRODUCES bead(stage) assigned to role with template
    steps_by_template = defaultdict(set)
    stages_by_template = defaultdict(set)
    closes = []  # (template file, stage-or-None, message, evidence)
    for f in sorted((root / "formulas").glob("*.formula.toml.j2")):
        cur = None
        for i, l in enumerate(f.read_text().splitlines(), 1):
            if l.strip() == "[[steps]]":
                cur = {"line": i}
                continue
            if cur is None:
                continue
            m = re.match(r"\s*(assignee|labels|template)\s*=\s*(.*)", l)
            if m:
                cur[m.group(1)] = m.group(2).strip().strip('"')
            if "template" in cur and "assignee" in cur and "labels" in cur and not cur.get("done"):
                cur["done"] = True
                st, role = stage_of(cur["labels"]), role_from_var(cur["assignee"])
                ev = f"{rel(f)}:{cur['line']}"
                edge(f"formula:{rel(f)}", "PRODUCES", f"bead:{st}", ev)
                if role is None:
                    issues.append({"status": "UNMAPPED ASSIGNEE", "where": ev, "message": cur["assignee"]})
                edge(f"bead:{st}", "ASSIGNED TO", f"agent:{role}", ev + f" via {cur['template']}")
                steps_by_template[cur["template"]].add(role)
                stages_by_template[cur["template"]].add(st)

    def formula_named(path):  # a pour names its formula by path; match the profile's formula by file name
        hits = [rel(f) for f in (root / "formulas").glob("*.formula.toml.j2") if f.name == Path(path).name]
        return hits[0] if hits else path

    # fenced lines in prompts: performer = role file's role, or the role(s) a template is assigned to
    for p in sorted(set(root.glob("roles/*.md")) | {root / f for f in roles.values()} | set(root.rglob("*.j2"))):
        if not p.exists() or {"formulas", "tests", "diagrams"}.intersection(p.relative_to(root).parts):
            continue
        r = rel(p)
        who = [role_of_file[r]] if r in role_of_file else sorted(x for x in steps_by_template.get(r, []) if x)
        fence = False
        for i, l in enumerate(p.read_text().splitlines(), 1):
            if l.strip().startswith("```"):
                fence = not fence
                continue
            cmds = [l] if fence else re.findall(r"`([^`]+)`", l)
            for c in cmds:
                for a in who or ["?"]:
                    ev = f"{r}:{i}"
                    if m := re.search(r"sc-compose bead (?:pour|attach) (\S+)", c):
                        edge(f"agent:{a}", "POURS", f"formula:{formula_named(m.group(1))}", ev)
                    if m := re.search(r"bd create .*-l stage:([\w-]+)", c):
                        edge(f"agent:{a}", "PRODUCES", f"bead:{m.group(1)}", ev)
                    if m := re.search(r"bd (?:list|show) .*-l stage:([\w-]+)", c):
                        edge(f"bead:{m.group(1)}", "CONSUMED BY", f"agent:{a}", ev)
                    if m := re.search(r"atm task close .*? (?:completed|refused|cancelled) --template (\S+)", c):
                        edge(f"agent:{a}", "PRODUCES", f"message:{m.group(1)}", ev)
                        for st in stages_by_template.get(r, ()):
                            closes.append((st, f"message:{m.group(1)}", ev))

    # task.close routes: string literals in match cases of the close implementation
    routes = set()
    for p in root.glob("*.py"):
        if p.name.startswith("test_"):
            continue
        for m in (n for n in ast.walk(ast.parse(p.read_text())) if isinstance(n, ast.Match)):
            for c in m.cases:
                routes |= {
                    n.value[6:]
                    for n in ast.walk(c.pattern)
                    if isinstance(n, ast.Constant) and str(n.value).startswith("stage:")
                }
    for x in list(E):  # noqa: PERF101 - this loop appends to E
        if x["to"].startswith("message:"):
            st = {e["from"][5:] for e in E if e["rel"] == "ASSIGNED TO" and e["to"] == x["from"]}
            if st & routes:
                edge(x["to"], "CONSUMED BY", "hook:task.close", f"routes {sorted(st & routes)}")
            else:
                issues.append({"status": "NO-HANDLER", "where": x["ev"], "message": x["to"]})
    for st, msg, ev in dict.fromkeys(
        closes
    ):  # a template's close must be routed for every bead type that uses the template
        if st not in routes:
            issues.append(
                {
                    "status": "NO-HANDLER",
                    "where": ev,
                    "message": f"{msg} closes bead:{st}, which task.close does not route",
                }
            )

    # sub-graphs: one per formula (pourers -> formula -> beads -> agents -> what they produce) + one per agent-created bead type
    def sub(seeds):
        keep, frontier = set(seeds), list(seeds)
        while frontier:
            n = frontier.pop()
            for x in E:
                if x["from"] == n and x["to"] not in keep and not x["to"].startswith("formula:"):
                    keep.add(x["to"])
                    frontier.append(x["to"])
        return [x for x in E if x["from"] in keep and (x["to"] in keep or x["to"].startswith("formula:"))] + [
            x for x in E if x["to"] in seeds and x["rel"] == "POURS"
        ]

    graphs = {}
    for f in sorted({x["from"] for x in E if x["from"].startswith("formula:")}):
        graphs[f] = sub([f])
    for b in sorted(
        {
            x["to"]
            for x in E
            if x["rel"] == "PRODUCES" and x["from"].startswith("agent:") and x["to"].startswith("bead:")
        }
    ):
        graphs[b] = [x for x in E if b in (x["from"], x["to"])]

    def mermaid(es):
        ids = {}
        nid = lambda n: ids.setdefault(n, f"n{len(ids)}")
        lines = ["flowchart TD"]
        for x in es:
            lines.append(f'  {nid(x["from"])}["{x["from"]}"] -->|{x["rel"].lower()}| {nid(x["to"])}["{x["to"]}"]')
        return "\n".join(dict.fromkeys(lines))

    model = {
        "root": str(root),
        "edges": E,
        "issues": issues,
        "graphs": [{"name": k, "edges": v, "mermaid": mermaid(v)} for k, v in graphs.items()],
    }
    return model


TEMPLATE = """---
required_variables: [root, graphs, issues]
---
<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>transaction compile</title>
<script type="module">import mermaid from "https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs"; mermaid.initialize({startOnLoad: true});</script>
<style>body{font:14px sans-serif;margin:1.5em}section{border:1px solid #ccc;padding:.5em 1em;margin:1em 0}.bad{color:#b00020}</style></head>
<body><h1>transaction compile: {{ graphs | length }} sub-graphs, {{ issues | length }} issues</h1><p>root: {{ root }}</p>
{% for i in issues %}<p class="bad">{{ i.status }} {{ i.where }} {{ i.message }}</p>{% endfor %}
{% for g in graphs %}<section><h2>{{ g.name }}</h2><pre class="mermaid">
{{ g.mermaid }}
</pre></section>{% endfor %}
</body></html>
"""
