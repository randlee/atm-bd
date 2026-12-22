"""Static transaction discovery for profile sources."""

import json
import re
import subprocess
import sys
import tempfile
import tomllib
from collections import defaultdict
from pathlib import Path

import sc_compose
import yaml

from ..models.route_contract import load_model
from . import hook_check
from .hook_contract import timeout_issues

# sc-compose 1.10 removed ScConfigError (its functions return ScError instead); 1.9 still raises it.
# Both are supported until the minimum is 1.10 (arch-comp@sc-compose, owner go-ahead 2026-12-21).
_RENDER_ERRORS = (IndexError, OSError, TypeError, ValueError, subprocess.TimeoutExpired, getattr(sc_compose, "ScConfigError", ValueError))  # fmt: skip

COLORS = {"agent": "#fde2e1,#b42318", "bead": "#dbeafe,#1d4ed8", "message": "#fef3c7,#b45309",
          "formula": "#dcfce7,#15803d", "hook": "#ede9fe,#6d28d9"}  # node fill,stroke by type  # fmt: skip


def _template_examples(text: str, *, required: bool) -> dict | None:
    """Return named metadata.examples contexts from sc-compose's parsed front matter."""
    parsed = sc_compose.parse_template_document(text)
    if isinstance(parsed, getattr(sc_compose, "ScError", ())):  # 1.10 returns the error instead of raising
        raise TypeError(f"{getattr(parsed, 'code', '')}: {getattr(parsed, 'message', '')}")
    examples = parsed.frontmatter.metadata.get("examples") if parsed.frontmatter else None
    if examples is None:
        if required:
            raise TypeError("metadata.examples front matter is required")
        return None
    if (
        not isinstance(examples, dict)
        or not examples
        or any(not isinstance(name, str) or not isinstance(values, dict) for name, values in examples.items())
    ):
        raise TypeError("metadata.examples must map example-set names to variable mappings")
    return examples


def _render(root: Path, path: Path, values: dict, scratch: Path, text: str) -> subprocess.CompletedProcess:
    """Render one named example context with the sc-compose CLI."""
    variables = scratch / "examples.json"
    variables.write_text(json.dumps(values), encoding="utf-8")
    args = [
        "sc-compose",
        "render",
        "--strict",
        "--root",
        str(root.resolve()),
        "--file",
        str(path.relative_to(root)),
        "--var-file",
        str(variables),
    ]
    if "{{{" in text:
        args.extend(["--brace-count", "3"])
    return subprocess.run(
        args,
        capture_output=True,
        timeout=60,
        text=True,
        check=False,
        stdin=subprocess.DEVNULL,
    )


def hook_stage(profile, root: Path) -> tuple[list[dict], list[dict]]:
    """Check the profile's hook specs against controlled adapters."""
    from ..profile import CoreProfile

    graphs, issues = [], []
    for relative, adapter in (getattr(profile, "hook_adapters", None) or CoreProfile().hook_adapters)().items():
        try:
            path = (root / relative).resolve()
            if not path.is_relative_to(root.resolve()):
                raise hook_check.SpecRefusal("SPEC_PATH", "Keep hook specs inside the profile root.")
            spec = yaml.safe_load(path.read_text(encoding="utf-8"))
            results = hook_check.check(spec, adapter)
            graphs.append({"path": str(relative), "dot": hook_check.dot(spec, results)})
            issues.extend(
                {
                    "stage": "hooks",
                    "status": "HOOK MISMATCH",
                    "where": f"{relative}:{r['edge']}",
                    "message": f"expected {r['expected']}; actual {r['actual']}",
                }
                for r in results
                if not r["ok"]
            )
        except (OSError, ValueError, TypeError, KeyError, StopIteration, yaml.YAMLError) as error:
            if not isinstance(error, hook_check.SpecRefusal):
                error = hook_check.SpecRefusal("SPEC_INVALID", f"Correct the hook spec: {error}")
            issues.append(
                {
                    "stage": "hooks",
                    "status": "HOOK SPEC INVALID",
                    "where": str(relative),
                    "message": f"{type(error).__name__}: {error}",
                }
            )
    return graphs, issues


def module_contract_issues(profile: dict, root: Path, sources: dict[str, Path]) -> list[dict]:
    from ..profile import TASK_HOOKS

    registered = [(path, "hook") for path in profile.get("hooks", {}).values()]
    if profile.get("routes"):
        registered.append(("atm_bd/route_hook.py", "cron" if profile.get("cron") else "hook"))
    if profile.get("cron"):
        registered.append((profile["cron"], "cron"))
    for hook in (*TASK_HOOKS, "cron"):
        path = f"scripts/{hook}.py"
        if (root / path).is_file() and (hook == "cron" or not profile.get("routes")):
            registered.append((path, "cron" if hook == "cron" else "hook"))
    issues = []
    for module, kind in dict.fromkeys(registered):
        path = (
            Path(__file__).parent.parent / "route_hook.py"
            if module == "atm_bd/route_hook.py"
            else (sources.get(module) or root / module)
        )
        if not path.is_file():
            path = next((value for key, value in sources.items() if key.endswith("/" + module)), path)
        try:
            errors = [f"{name}: declare exactly one integer {name}" for name in timeout_issues(path, kind)]
        except (OSError, SyntaxError) as error:
            errors = [f"module unreadable: {error}; supply a valid Python module"]
        issues.extend({"status": "HOOK_CONTRACT_INVALID", "where": module, "message": error} for error in errors)
    return issues


def verify_hook_contract(config, repo):
    from .. import plugins
    from ..cron_errors import CommandFailure
    from ..profile import profile_manifest

    assets = plugins.registry().get(config.plugin.profile)
    if assets:
        profile = profile_manifest(assets, config.plugin.profile)
        root = repo / ".claude" / "skills" / config.plugin.profile
        issues = module_contract_issues(profile, root, {})
        if issues:
            issue = issues[0]
            raise CommandFailure(f"{issue['status']}: {issue['where']}: {issue['message']}")


def compile_transactions(root: Path, *, sources: dict[str, Path] | None = None) -> dict:
    sources = sources or {p.relative_to(root).as_posix(): p for p in root.rglob("*") if p.is_file()}
    profile = tomllib.loads(sources["profile.toml"].read_text())
    roles = tomllib.loads(sources["roles.toml"].read_text())["roles"]
    roles = {role: f"roles/{Path(path).name}" for role, path in roles.items()}
    role_of_file = {f: r for r, f in roles.items()}
    rel = lambda p: p.as_posix()
    source = lambda p: sources[rel(p)]
    E, issues = [], []
    issues.extend(module_contract_issues(profile, root, sources))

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
    formula_templates = {
        Path(path) for path in sources if Path(path).parent.name == "formulas" and path.endswith(".formula.toml.j2")
    }
    template_sets = {}
    for f in sorted(Path(path) for path in sources if path.endswith(".j2")):
        if {"tests", "diagrams"}.intersection(f.parts):
            continue
        formula = f in formula_templates
        text = source(f).read_text(encoding="utf-8")
        try:
            examples = _template_examples(text, required=True)
            assert examples is not None
            template_sets[rel(f)] = {"examples": examples, "sets": {}}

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

            with tempfile.TemporaryDirectory(prefix="atm-bd-template-") as temporary:
                scratch = Path(temporary)
                rendered = []
                for name, values in examples.items():
                    result = _render(root, source(f), values, scratch, text)
                    if result.returncode:
                        raise ValueError(result.stderr.strip() or f"sc-compose exited {result.returncode}")
                    template_sets[rel(f)]["sets"][name] = result.stdout
                    if formula:
                        document = tomllib.loads(result.stdout)
                        steps = document.get("steps", [])
                        if not isinstance(steps, list):
                            raise TypeError("rendered formula steps must be an array")
                        example_roles = {}
                        collect(values, example_roles)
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
        except _RENDER_ERRORS as error:
            template_sets.pop(rel(f), None)
            issues.append(
                {
                    "status": "FORMULA RENDER ERROR" if formula else "TEMPLATE RENDER ERROR",
                    "where": rel(f),
                    "message": str(error),
                }
            )
            continue
        if not formula:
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

    def formula_named(path):  # a pour names its formula by path; match the profile's formula by file name
        hits = [rel(f) for f in formula_templates if f.name == Path(path).name]
        return hits[0] if hits else path

    # fenced lines in prompts: performer = role file's role, or the role(s) a template is assigned to
    prompt_files = {Path(path) for path in sources if path.endswith(".j2") or path in roles.values()}
    for p in sorted(prompt_files):
        if {"formulas", "tests", "diagrams"}.intersection(p.parts):
            continue
        r = rel(p)
        who = [role_of_file[r]] if r in role_of_file else sorted(x for x in steps_by_template.get(r, []) if x)
        rendered_sets = template_sets.get(r, {}).get("sets", {}) if p.suffix == ".j2" else {"": source(p).read_text()}
        for set_name, content in rendered_sets.items():
            fence = False
            for i, l in enumerate(content.splitlines(), 1):
                if l.strip().startswith("```"):
                    fence = not fence
                    continue
                cmds = [l] if fence else re.findall(r"`([^`]+)`", l)
                for c in cmds:
                    for a in who or ["?"]:
                        ev = f"{r}:{set_name}:{i}" if set_name else f"{r}:{i}"
                        if m := re.search(
                            r"sc-compose bead (?:pour|attach)(?: ([^-\s]\S*))?(?:.*--request <?([^\s<>]+?)>?\.request\.json)?",
                            c,
                        ):
                            named = m.group(1) or (m.group(2) and f"{m.group(2)}.formula.toml.j2")
                            if not named:
                                issues.append({"status": "UNNAMED POUR", "where": ev, "message": c.strip()})
                            edge(f"agent:{a}", "POURS", f"formula:{formula_named(named or '?')}", ev)
                        if m := re.search(r"bd create .*(?:-l|--labels)\s+\S*stage:([\w-]+)|-file \S*?([\w-]+)-bead\.", c):  # fmt: skip
                            edge(f"agent:{a}", "PRODUCES", f"bead:{m.group(1) or m.group(2)}", ev)
                        if m := re.search(r"bd (?:list|show) .*-l stage:([\w-]+)", c):
                            edge(f"bead:{m.group(1)}", "CONSUMED BY", f"agent:{a}", ev)
                        if m := re.search(r"atm task close .*? (?:completed|refused|cancelled) --template (\S+)", c):
                            edge(f"agent:{a}", "PRODUCES", f"message:{m.group(1)}", ev)

    # Route declarations are the profile's dispatch contract.
    routes, seen = set(), set()
    for row in profile.get("routes", []):
        script = next((path for path in sources if path.endswith("/" + row["script"])), row["script"])
        script_path = sources.get(script, root / script)
        sys.path.insert(0, str(script_path.parent))
        try:
            load_model(row["model"])
        except (ImportError, AttributeError, TypeError, ValueError) as error:
            issues.append({"status": "MODEL INVALID", "where": row["model"], "message": str(error)})
        finally:
            sys.path.pop(0)
        if not script_path.is_file():
            issues.append({"status": "SCRIPT MISSING", "where": row["script"], "message": "add the route script"})
        for kind in row["types"]:
            key = (row["hook"], kind)
            if key in seen:
                issues.append(
                    {"status": "DUPLICATE ROUTE", "where": str(key), "message": "keep one route per hook and type"}
                )
            seen.add(key)
            if row["hook"] == "task.close":
                template = profile.get("templates", {}).get(kind, kind)
                edge(f"message:{template}", "CONSUMED BY", "hook:task.close", f"profile.toml route {kind}")
        if row["hook"] == "task.close":
            routes.update(stage.removeprefix("stage:") for stage in row.get("stages", []))

    for b in sorted({x["from"] for x in E if x["rel"] == "CONSUMED BY" and x["from"].startswith("bead:")}):
        if not any(x["to"] == b and x["rel"] == "PRODUCES" for x in E):
            issues.append(
                {"status": "MISSING TRANSACTION", "where": "", "message": f"{b} is consumed but nothing produces it"}
            )

    # sub-graphs: one per formula (pourers -> formula -> beads -> agents -> what they produce) + one per agent-created bead type
    def sub(seeds, edges=None):
        edges = E if edges is None else edges
        keep, frontier = set(seeds), list(seeds)
        while frontier:
            n = frontier.pop()
            for x in edges:
                if x["from"] == n and x["to"] not in keep and not x["to"].startswith("formula:"):
                    keep.add(x["to"])
                    frontier.append(x["to"])
        return [x for x in edges if x["from"] in keep and (x["to"] in keep or x["to"].startswith("formula:"))] + [
            x for x in edges if x["to"] in seeds and x["rel"] == "POURS"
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

    def dot(es):  # Graphviz: one row per node type; input formulas on top, poured formulas on the bottom row
        ids = {}
        nid = lambda n: ids.setdefault(n, f"n{len(ids)}")
        kind = lambda n: n.split(":")[0]
        name = lambda n: n.split(":", 1)[-1].rsplit("/", 1)[-1]
        nodes = list(dict.fromkeys(n for x in es for n in (x["from"], x["to"])))
        sources = {x["from"] for x in es}
        lines = ['digraph G { newrank=true; nodesep=0.3; ranksep=0.45;',
                 'node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=11, margin="0.12,0.05"];',
                 'edge [fontname="Helvetica", fontsize=9, color="#777", fontcolor="#555"];']  # fmt: skip
        for n in nodes:
            fill, stroke = COLORS.get(kind(n), "#eeeeee,#999999").split(",")
            lines.append(f'{nid(n)} [label="{kind(n)}\\n{name(n)}", fillcolor="{fill}", color="{stroke}"];')
        poured = [n for n in nodes if kind(n) == "formula" and n not in sources]
        rows = [("source", [n for n in nodes if kind(n) == "formula" and n not in poured])]
        rows += [("same", [n for n in nodes if kind(n) == k]) for k in ("bead", "agent", "message", "hook")]
        rows += [("sink", poured)]
        lines += ["{ rank=" + r + "; " + " ".join(nid(n) for n in ns) + " }" for r, ns in rows if ns]
        above = next((ns for _, ns in reversed(rows[1:-1]) if ns), [])  # pin poured formulas below the last row
        lines += [f"{nid(a)} -> {nid(b)} [style=invis];" for a in above for b in poured]
        lines += [f'{nid(x["from"])} -> {nid(x["to"])} [label="{x["rel"].lower()}"];' for x in es]
        return "\n".join(dict.fromkeys(lines)) + "\n}"

    template_graphs = []
    for path, data in template_sets.items():
        examples = data["examples"]
        keys = sorted({key for values in examples.values() for key in values})
        differing = [
            key for key in keys if len({json.dumps(v.get(key), sort_keys=True) for v in examples.values()}) > 1
        ]
        branches = []
        for name, values in examples.items():
            edges = [e for e in E if e["ev"].startswith(f"{path}:{name}:")]
            if path.endswith(".formula.toml.j2"):
                allowed = [e for e in E if not e["ev"].startswith(f"{path}:") or e in edges]
                edges = sub([f"formula:{path}"], allowed)
            condition = (
                ", ".join(f"{key}={json.dumps(values.get(key), sort_keys=True)}" for key in differing) or "all values"
            )
            branches.append({"name": name, "condition": condition, "edges": edges, "dot": dot(edges)})
        edge_sets = [frozenset((e["from"], e["rel"], e["to"]) for e in b["edges"]) for b in branches]
        varies = len(set(edge_sets)) > 1
        if varies and path.endswith(".formula.toml.j2"):
            main = frozenset((e["from"], e["rel"], e["to"]) for e in graphs.get(f"formula:{path}", []))
            branches = [b for b, edges in zip(branches, edge_sets) if edges != main]
        if varies and branches:
            template_graphs.append({"path": path, "branches": branches})

    files = sorted(
        path
        for path in sources
        if (Path(path).suffix in {".py", ".j2"} or path in roles.values())
        and not {"tests", "diagrams"}.intersection(Path(path).parts)
    )
    hooks = [
        {"hook": Path(p).stem, "entry": p, "impl": [], "diagrams": []}
        for p in sources
        if len(Path(p).parts) == 4
        and Path(p).parts[:1] == ("skills",)
        and Path(p).parts[2] == "scripts"
        and p.endswith(".py")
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
    return {
        "profile": profile.get("name", root.name),
        "version": profile.get("version", ""),
        "preprocess": {
            "roles": [
                {"role": r, "file": f, "exists": f in sources and source(Path(f)).is_file()} for r, f in roles.items()
            ],
            "hooks": hooks,
            "close_types": profile.get("close_types") or [],
            "files": files,
        },
        "discovery": {"counts": counts, "facts": facts},
        "link": {
            "task_close_routes": sorted(routes),
            "templates": template_graphs,
            "hook_graphs": [],
            "graphs": [
                {"bead_type": k, "producers": sum(x["rel"] == "PRODUCES" for x in v), "dot": dot(v)}
                for k, v in graphs.items()
            ],
        },
        "root": str(root),
        "edges": E,
        "issues": issues,
        "graphs": [{"name": k, "edges": v, "dot": dot(v)} for k, v in graphs.items()],
    }
