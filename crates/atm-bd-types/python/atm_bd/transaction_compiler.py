"""Static transaction discovery for profile sources."""

import ast
import json
import re
import subprocess
import tempfile
import tomllib
from collections import defaultdict
from pathlib import Path

import sc_compose


def _template_examples(text: str, *, required: bool) -> dict | None:
    """Return named metadata.examples contexts from sc-compose's parsed front matter."""
    parsed = sc_compose.parse_template_document(text)
    frontmatter = parsed.frontmatter
    metadata = {} if frontmatter is None else frontmatter.metadata
    if not isinstance(metadata, dict):
        raise TypeError("template metadata front matter must be a mapping")
    if "examples" not in metadata:
        if required:
            raise TypeError("metadata.examples front matter must be a mapping of named sets")
        return None
    examples = metadata["examples"]
    if (
        not isinstance(examples, dict)
        or not examples
        or any(
            not isinstance(name, str) or not name or not isinstance(values, dict) for name, values in examples.items()
        )
    ):
        raise TypeError("metadata.examples must map example-set names to variable mappings")
    return examples


def _render(root: Path, path: Path, values: dict, scratch: Path, text: str) -> subprocess.CompletedProcess:
    """Render one named example context with the sc-compose CLI."""
    scratch.mkdir(parents=True, exist_ok=True)
    variables = scratch / "examples.json"
    variables.write_text(json.dumps(values), encoding="utf-8")
    args = ["sc-compose", "render", "--strict"]
    if "{{{" in text:
        args.extend(["--brace-count", "3"])
    args.extend(["--root", str(root.resolve()), "--file", str(path.relative_to(root)), "--var-file", str(variables)])
    return subprocess.run(
        args,
        capture_output=True,
        timeout=60,
        text=True,
        check=False,
        stdin=subprocess.DEVNULL,
    )


def compile_transactions(root: Path) -> dict:
    profile = tomllib.loads((root / "profile.toml").read_text())
    roles = tomllib.loads((root / "roles.toml").read_text())["roles"]
    role_of_file = {f: r for r, f in roles.items()}
    rel = lambda p: str(p.relative_to(root))
    E, issues = [], []

    def edge(a, rel_, b, ev):
        E.append({"from": a, "rel": rel_, "to": b, "ev": ev})

    def role_from_var(v, example_roles):  # assignee variable -> role from a role name or this example context
        v = re.sub(r"[{}\s]", "", v or "").split("|")[0]
        last = v.split(".")[-1]
        direct = next((c for c in (last, last.replace("_", "-")) if c in roles), None)
        matches = example_roles.get(v, set())
        return direct or (next(iter(matches)) if len(matches) == 1 else None)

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
    formula_templates = sorted((root / "formulas").glob("*.formula.toml.j2"))
    for f in formula_templates:
        text = f.read_text(encoding="utf-8")
        try:
            examples = _template_examples(text, required=True)

            def collect(value, example_roles):
                if isinstance(value, dict):
                    for key, child in value.items():
                        role = key if key in roles else str(key).replace("_", "-")
                        if role in roles and isinstance(child, str):
                            example_roles.setdefault(child, set()).add(role)
                        collect(child, example_roles)
                elif isinstance(value, list):
                    for child in value:
                        collect(child, example_roles)

            with tempfile.TemporaryDirectory(prefix="atm-bd-formula-") as temporary:
                scratch = Path(temporary)
                rendered = []
                for name, values in examples.items():
                    example_roles = {}
                    collect(values, example_roles)
                    result = _render(root, f, values, scratch, text)
                    if result.returncode:
                        raise ValueError(result.stderr.strip() or f"sc-compose exited {result.returncode}")
                    document = tomllib.loads(result.stdout)
                    steps = document.get("steps", [])
                    if not isinstance(steps, list):
                        raise TypeError("rendered formula steps must be an array")
                    rendered.extend((name, step, example_roles) for step in steps)
        except FileNotFoundError as error:
            if error.filename not in (None, "sc-compose"):
                raise
            issues.append(
                {
                    "status": "SC-COMPOSE MISSING",
                    "where": rel(f),
                    "message": f"sc-compose was not found on PATH; install sc-compose 1.9.0, then rerun atm-bd compile {profile.get('name', root.name)}",
                }
            )
            continue
        except (
            IndexError,
            OSError,
            TypeError,
            ValueError,
            subprocess.TimeoutExpired,
            sc_compose.ScConfigError,
        ) as error:
            issues.append({"status": "FORMULA RENDER ERROR", "where": rel(f), "message": str(error)})
            continue
        for i, (example_name, step, example_roles) in enumerate(rendered, 1):
            if not isinstance(step, dict):
                continue
            metadata = step.get("metadata", {})
            if (
                not isinstance(metadata, dict)
                or not all(key in step for key in ("assignee", "labels"))
                or "template" not in metadata
            ):
                continue
            st, role = stage_of(" ".join(step["labels"])), role_from_var(step["assignee"], example_roles)
            template = metadata["template"]
            ev = f"{rel(f)}:{example_name}:step {i}"
            edge(f"formula:{rel(f)}", "PRODUCES", f"bead:{st}", ev)
            if role is None:
                issues.append({"status": "UNMAPPED ASSIGNEE", "where": ev, "message": step["assignee"]})
            edge(f"bead:{st}", "ASSIGNED TO", f"agent:{role}", ev + f" via {template}")
            steps_by_template[template].add(role)
            stages_by_template[template].add(st)

    formula_paths = {path.resolve() for path in formula_templates}
    for f in sorted(root.rglob("*.j2")):
        if f.resolve() in formula_paths or {"tests", "diagrams"}.intersection(f.relative_to(root).parts):
            continue
        text = f.read_text(encoding="utf-8")
        try:
            examples = _template_examples(text, required=False)
            if examples is None:
                continue
            with tempfile.TemporaryDirectory(prefix="atm-bd-template-") as temporary:
                scratch = Path(temporary)
                for name, values in examples.items():
                    result = _render(root, f, values, scratch, text)
                    if result.returncode:
                        raise ValueError(result.stderr.strip() or f"sc-compose exited {result.returncode}")
        except FileNotFoundError as error:
            if error.filename not in (None, "sc-compose"):
                raise
            issues.append(
                {
                    "status": "SC-COMPOSE MISSING",
                    "where": rel(f),
                    "message": f"sc-compose was not found on PATH; install sc-compose 1.9.0, then rerun atm-bd compile {profile.get('name', root.name)}",
                }
            )
        except (
            IndexError,
            OSError,
            TypeError,
            ValueError,
            subprocess.TimeoutExpired,
            sc_compose.ScConfigError,
        ) as error:
            issues.append({"status": "TEMPLATE RENDER ERROR", "where": rel(f), "message": str(error)})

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
                    if m := re.search(r"bd create .*(?:-l|--labels)\s+\S*stage:([\w-]+)", c):
                        edge(f"agent:{a}", "PRODUCES", f"bead:{m.group(1)}", ev)
                    if m := re.search(r"bd (?:list|show) .*-l stage:([\w-]+)", c):
                        edge(f"bead:{m.group(1)}", "CONSUMED BY", f"agent:{a}", ev)
                    if m := re.search(r"atm task close .*? (?:completed|refused|cancelled) --template (\S+)", c):
                        edge(f"agent:{a}", "PRODUCES", f"message:{m.group(1)}", ev)
                        for st in stages_by_template.get(r, ()):
                            closes.append((st, f"message:{m.group(1)}", ev))

    # task.close routes: string literals in match cases of the close implementation
    routes = set()
    for p in root.rglob("*.py"):
        if p.name.startswith("test_") or {"tests", "diagrams"}.intersection(p.relative_to(root).parts):
            continue
        for m in (n for n in ast.walk(ast.parse(p.read_text())) if isinstance(n, ast.Match)):
            for c in m.cases:
                routes |= {
                    n.value[6:]
                    for n in ast.walk(c.pattern)
                    if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.startswith("stage:")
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

    for b in sorted({x["from"] for x in E if x["rel"] == "CONSUMED BY" and x["from"].startswith("bead:")}):
        if not any(x["to"] == b and x["rel"] == "PRODUCES" for x in E):
            issues.append(
                {"status": "MISSING TRANSACTION", "where": "", "message": f"{b} is consumed but nothing produces it"}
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

    files = sorted(
        str(p.relative_to(root))
        for p in root.rglob("*")
        if p.is_file()
        and (p.suffix in {".py", ".j2"} or str(p.relative_to(root)) in roles.values())
        and not {"tests", "diagrams"}.intersection(p.relative_to(root).parts)
    )
    hooks = [
        {"hook": p.stem, "entry": str(p.relative_to(root)), "impl": [], "diagrams": []}
        for p in root.glob("skills/*/scripts/*.py")
    ]
    facts = [
        {
            "kind": {"PRODUCES": "PRODUCE", "POURS": "POUR", "CONSUMED BY": "CONSUME", "ASSIGNED TO": "DISPATCH"}.get(
                e["rel"], e["rel"]
            ),
            "where": e["ev"].split(":", 1)[0],
            "line": e["ev"].split(":", 1)[-1],
            "from": e["from"],
            "to": e["to"],
        }
        for e in E
    ]
    counts = {kind: sum(f["kind"] == kind for f in facts) for kind in sorted({f["kind"] for f in facts})}
    for issue in issues:
        issue["stage"] = "link"
    model = {
        "profile": profile.get("name", root.name),
        "version": profile.get("version", ""),
        "preprocess": {
            "roles": [{"role": r, "file": f, "exists": (root / f).is_file()} for r, f in roles.items()],
            "hooks": hooks,
            "close_types": profile.get("close_types") or [],
            "files": files,
        },
        "discovery": {"counts": counts, "facts": facts},
        "link": {
            "task_close_routes": sorted(routes),
            "graphs": [
                {"bead_type": k, "producers": sum(x["rel"] == "PRODUCES" for x in v), "mermaid": mermaid(v)}
                for k, v in graphs.items()
            ],
        },
        "root": str(root),
        "edges": E,
        "issues": issues,
        "graphs": [{"name": k, "edges": v, "mermaid": mermaid(v)} for k, v in graphs.items()],
    }
    return model
