"""Acceptance checks for the transaction compiler and its language boundary."""

from __future__ import annotations

import json
import os
import re
import shutil
import tomllib
from pathlib import Path

import pytest
from atm_bd import cli, transaction_compiler

FIXTURE = Path(__file__).parents[1] / "fixtures" / "transaction-profile"
ALWAYS = {
    "hexide",
    "architect",
    "reviewer",
    "dev",
    "qa",
    "quality",
    "finding",
    "land",
    "review",
    "fix",
    "lead",
    "planner",
    "simplify",
    "sanity",
    "assignment",
}
FRAMEWORK = {
    "task",
    "assign",
    "start",
    "close",
    "cron",
    "stage",
    "template",
    "formula",
    "formulas",
    "diagrams",
    "roles",
    "role",
    "profile",
    "metadata",
    "labels",
    "assignee",
    "needs",
    "id",
    "skills",
    "skill",
    "scripts",
    "hook",
    "phase",
    "bd",
    "atm",
    "module",
}


def _run_profile(root: Path, tmp_path: Path, monkeypatch, target_name: str = "source") -> dict:
    target = tmp_path / target_name
    shutil.copytree(root, target, symlinks=True)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("ATM_HOME", str(tmp_path))
    profile = tomllib.loads((target / "profile.toml").read_text())
    assert cli.compile_profile(profile["name"], target) == 0
    report = target / "site/reports" / cli._reports_version() / profile["name"]
    page = (report / "compiler.html").read_text()
    assert page.index("Files to scan") < page.index("Fact counts") < page.index("digraph G")
    assert "<iframe" not in page and not list(report.glob("stage*"))
    return json.loads((report / "compiler.json").read_text())


def test_mini_profile(tmp_path, monkeypatch, capsys):
    model = _run_profile(FIXTURE, tmp_path, monkeypatch)
    assert len(model["edges"]) == 56
    assert len(model["graphs"]) == 5
    assert model["issues"] == []
    assert model["root"] == "."
    assert not any(t["path"] == "formulas/phase-end.formula.toml.j2" for t in model["link"]["templates"])
    value_sets = (
        (tmp_path / "source/site/reports" / cli._reports_version() / "mini/compiler.html")
        .read_text()
        .split("<h2>Branches by template values</h2>", 1)[1]
    )
    assert "formulas/phase-end.formula.toml.j2" not in value_sets
    source = tmp_path / "source"
    (source / "test_poison.py").write_text('match stage:\n    case "stage:other": pass\n')
    (source / "tests").mkdir()
    (source / "tests" / "noise.j2").write_text("`bd create x -l stage:other`\n")
    assert transaction_compiler.compile_transactions(source)["edges"] == model["edges"]
    hook = source / "task_close_impl.py"
    hook.write_text(hook.read_text().replace(' | "stage:plan"', ""))
    assert cli.compile_profile("mini", source) == 1
    errors = capsys.readouterr().err
    assert "NO-HANDLER " in errors and "bead:plan" in errors


def test_external_profile(tmp_path, monkeypatch):
    source = os.environ.get("ATM_BD_COMPILER_PROFILE")
    if not source:
        pytest.skip("Set ATM_BD_COMPILER_PROFILE to the external acceptance profile checkout")
    model = _run_profile(Path(source), tmp_path, monkeypatch)
    assert len(model["graphs"]) == int(os.environ["ATM_BD_COMPILER_GRAPHS"])
    assert model["issues"] == []


def test_compiler_report_is_one_html_page(tmp_path, monkeypatch):
    """Rand 10 Dec 22:49 / 11 Dec 08:26: one HTML page; Graphviz graphs, one row per node type, colored by type, file names only."""
    target = tmp_path / "source&project"
    shutil.copytree(FIXTURE, target, symlinks=True)
    (tmp_path / ".git").mkdir()
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("ATM_HOME", str(tmp_path))
    assert cli.compile_profile("mini", target) == 0
    page = (tmp_path / "site/reports" / cli._reports_version() / "mini/compiler.html").read_text()
    assert page.count('<pre class="dot"') >= 5 and "viz-standalone" in page
    assert "agent\\nplanner" in page and "{ rank=same;" in page and "{ rank=sink;" in page
    assert ".claude/references/" not in page and "source&amp;project" in page


def _terms(root: Path) -> tuple[set[str], set[str]]:
    parts, whole = set(ALWAYS), set()

    def split(value):
        parts.update(w.lower() for w in re.split(r"[^A-Za-z]+", str(value)) if len(w) > 1)

    profile = tomllib.loads((root / "profile.toml").read_text())
    split(profile["name"])
    roles = tomllib.loads((root / "roles.toml").read_text())["roles"]
    for role, file in roles.items():
        split(role)
        whole.add(Path(file).name.split(".")[0].lower())
    for file in list(root.rglob("*.j2")) + list(root.glob("*.py")):
        if "tests" not in file.parts and "diagrams" not in file.parts:
            whole.add(file.name.split(".")[0].lower())
    for file in (root / "formulas").glob("*.formula.toml.j2"):
        metadata = False
        for row in file.read_text().splitlines():
            if row.strip() == "[[steps]]":
                metadata = False
            elif row.strip() == "[steps.metadata]":
                metadata = True
            elif row.strip().startswith("["):
                metadata = False
            match = re.match(r"\s*([\w.]+)\s*=\s*(.*)$", row)
            if not match:
                continue
            key, value = match.groups()
            if metadata:
                whole.add(key.lower())
            if key in {"assignee", "labels"}:
                for found in re.findall(r"stage:([\w-]+)|{{\s*([\w.]+)", value):
                    split("".join(found))
            if key == "id":
                whole.add(value.strip().strip('"').lower())
    return parts - FRAMEWORK, whole - FRAMEWORK


def test_no_profile_vocabulary():
    roots = [FIXTURE]
    if source := os.environ.get("ATM_BD_COMPILER_PROFILE"):
        roots.append(Path(source))
    compiler = Path(transaction_compiler.__file__)
    code = "\n".join(p.read_text() for p in [compiler, *sorted((compiler.parent / "compiler_templates").glob("*.j2"))])
    for root in roots:
        parts, whole = _terms(root)
        violations = []
        for number, row in enumerate(code.splitlines(), 1):
            for token in re.findall(r"[A-Za-z0-9][A-Za-z0-9_-]*", row):
                lower = token.lower()
                bad = ({lower} & whole) or (set(re.split(r"[_-]+", lower)) & parts)
                if bad:
                    violations.append(f"{number}: {token} ({', '.join(sorted(bad))})")
        assert not violations, "compiler contains profile-specific terms:\n" + "\n".join(violations)


def test_formula_steps_come_from_one_render_with_examples(tmp_path, monkeypatch):
    import subprocess

    source = tmp_path / "source"
    shutil.copytree(FIXTURE, source)
    for file in (source / "formulas").glob("*.j2"):
        if not file.name.startswith("wave."):
            file.unlink()
    formula = next((source / "formulas").glob("*.j2"))
    formula.write_text(formula.read_text().replace("{{ item.", "{{{ item.").replace(" }}", " }}}"))
    calls = []

    def render(argv, **kwargs):
        if argv[argv.index("--file") + 1] != str(formula.relative_to(source)):
            return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")
        calls.append(argv)
        examples = json.loads(Path(argv[argv.index("--var-file") + 1]).read_text())
        assert examples == {"work": [{"id": "w1", "dev": "d1", "stage": "dev"}]}
        return subprocess.CompletedProcess(
            argv,
            0,
            stdout="""
[[steps]]
assignee = "d1"
labels = ["stage:one"]
[steps.metadata]
template = "templates/dev.xml.j2"
[[steps]]
assignee = "d1"
labels = ["stage:two"]
[steps.metadata]
template = "templates/dev.xml.j2"
""",
            stderr="",
        )

    monkeypatch.setattr(transaction_compiler.subprocess, "run", render)
    model = transaction_compiler.compile_transactions(source)
    assert len(calls) == 1 and calls[0][1:3] == ["render", "--strict"]
    assert calls[0][calls[0].index("--brace-count") + 1] == "3"
    produced = {e["to"] for e in model["edges"] if e["from"].startswith("formula:")}
    assert produced == {"bead:one", "bead:two"}
    assert any(e["from"] == "bead:two" and e["to"] == "agent:dev" for e in model["edges"])


def test_formula_render_failure_reports_issue_without_source_steps(tmp_path, monkeypatch):
    import subprocess

    source = tmp_path / "source"
    shutil.copytree(FIXTURE, source)
    calls = []

    def render(argv, **kwargs):
        calls.append(argv)
        return subprocess.CompletedProcess(argv, 1, stdout="", stderr="render refused")

    monkeypatch.setattr(transaction_compiler.subprocess, "run", render)
    model = transaction_compiler.compile_transactions(source)
    errors = [i for i in model["issues"] if i["status"] == "FORMULA RENDER ERROR"]
    assert len(calls) == len(list(source.rglob("*.j2")))
    assert len(errors) == len(list((source / "formulas").glob("*.formula.toml.j2")))
    assert all("render refused" in i["message"] for i in errors)
    assert not any(e["from"].startswith("formula:") for e in model["edges"])


def test_formula_without_examples_is_reported_without_invented_values(tmp_path, monkeypatch):
    import subprocess

    source = tmp_path / "source"
    shutil.copytree(FIXTURE, source)
    for file in (source / "formulas").glob("*.j2"):
        if not file.name.startswith("phase-end."):
            file.unlink()
    formula = next((source / "formulas").glob("*.j2"))
    text = formula.read_text()
    formula.write_text(re.sub(r"(?m)^metadata:\n  examples:\n(?:    .*\n|      .*\n)+", "", text))
    calls = []

    def render(argv, **kwargs):
        calls.append(argv[argv.index("--file") + 1])
        return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")

    monkeypatch.setattr(transaction_compiler.subprocess, "run", render)
    model = transaction_compiler.compile_transactions(source)
    assert str(formula.relative_to(source)) not in calls
    assert any(i["status"] == "FORMULA RENDER ERROR" and "metadata.examples" in i["message"] for i in model["issues"])
    assert not any(e["from"].startswith("formula:") for e in model["edges"])


def test_all_named_sets_render_and_drive_separate_graphs(tmp_path, monkeypatch):
    import subprocess

    source = tmp_path / "source"
    shutil.copytree(FIXTURE, source)
    for file in (source / "formulas").glob("*.j2"):
        if not file.name.startswith("phase-end."):
            file.unlink()
    formula = next((source / "formulas").glob("*.j2"))
    formula.write_text(
        formula.read_text().replace(
            'default: {lead: "l1", qa: "q1", architect: "a1"}',
            'default: {lead: "l1", qa: "q1", architect: "a1"}\n'
            '    with_fixes: {lead: "other", qa: "q1", architect: "a1"}',
        )
    )
    template = source / "templates/done-close.md.j2"
    template.write_text(
        "---\n"
        "required_variables: []\n"
        "metadata:\n"
        "  examples:\n"
        "    default: {}\n"
        "    with_fixes: {fixes: true}\n"
        "---\n"
        "done\n"
    )
    calls = []

    def render(argv, **kwargs):
        path = argv[argv.index("--file") + 1]
        variables = json.loads(Path(argv[argv.index("--var-file") + 1]).read_text())
        calls.append((path, variables))
        output = '[[steps]]\nid = "ok"\nassignee = "l1"\nlabels = ["stage:land"]\n[steps.metadata]\ntemplate = "templates/land.xml.j2"\n'
        if path == str(formula.relative_to(source)) and variables["lead"] == "other":
            output = output.replace('"stage:land"', '"stage:other"')
        return subprocess.CompletedProcess(
            argv, 0, stdout=output if path == str(formula.relative_to(source)) else "", stderr=""
        )

    monkeypatch.setattr(transaction_compiler.subprocess, "run", render)
    model = transaction_compiler.compile_transactions(source)
    template_calls = [(path, values) for path, values in calls if path == "templates/done-close.md.j2"]
    assert template_calls == [("templates/done-close.md.j2", {}), ("templates/done-close.md.j2", {"fixes": True})]
    formula_edges = [edge for edge in model["edges"] if edge["from"].startswith("formula:")]
    assert any(edge["to"] == "bead:land" for edge in formula_edges)
    assert any(edge["to"] == "bead:other" for edge in formula_edges)
    graph = next(item for item in model["link"]["templates"] if item["path"] == str(formula.relative_to(source)))
    branches = {item["name"]: item for item in graph["branches"]}
    assert set(branches) == {"default", "with_fixes"}
    assert branches["default"]["condition"] == 'lead="l1"'
    assert branches["with_fixes"]["condition"] == 'lead="other"'
    assert {
        edge["to"]
        for edge in branches["default"]["edges"]
        if edge["rel"] == "PRODUCES" and edge["from"].startswith("formula:")
    } == {"bead:land"}
    assert {
        edge["to"]
        for edge in branches["with_fixes"]["edges"]
        if edge["rel"] == "PRODUCES" and edge["from"].startswith("formula:")
    } == {"bead:other"}
    assert not any(issue["status"] == "TEMPLATE RENDER ERROR" for issue in model["issues"])


def test_missing_sc_compose_is_an_actionable_issue(tmp_path, monkeypatch, capsys):
    source = tmp_path / "source"
    shutil.copytree(FIXTURE, source)

    def missing(*args, **kwargs):
        raise FileNotFoundError(2, "No such file or directory", "sc-compose")

    monkeypatch.setattr(transaction_compiler.subprocess, "run", missing)
    model = transaction_compiler.compile_transactions(source)
    missing_issues = [issue for issue in model["issues"] if issue["status"] == "SC-COMPOSE MISSING"]
    assert len(missing_issues) == len(list(source.rglob("*.j2")))
    remedy = "sc-compose was not found on PATH; install sc-compose 1.9.0, then rerun atm-bd compile mini"
    assert all(issue["message"] == remedy for issue in missing_issues)
    assert cli.compile_profile("mini", source) == 1
    assert "SC-COMPOSE MISSING" in capsys.readouterr().err


def test_compile_falls_back_to_split_installed_profile(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("ATM_HOME", str(tmp_path / "atm-home"))
    source = tmp_path / "installed" / "assets"
    skill = source / "skills/mini"
    skill.parent.mkdir(parents=True)
    shutil.copytree(FIXTURE, skill)
    shutil.move(str(skill / "roles.toml"), source / "roles.toml")
    shutil.move(str(skill / "roles"), source / "roles")
    shutil.copy2(skill / "profile.toml", source / "profile.toml")
    (source.parent / "task_close_impl.py").write_text((FIXTURE / "task_close_impl.py").read_text())
    (skill / "task_close_impl.py").unlink()
    (skill / "tests").mkdir()
    (skill / "tests/test_poison.py").write_text("invalid python (")
    (skill / "diagrams").mkdir()
    (skill / "diagrams/noise.j2").write_text("`bd create x -l stage:noise`")
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / ".git").mkdir()
    monkeypatch.setattr(cli.plugins, "registry", lambda: {"mini": source})
    assert cli.compile_profile("mini", repo) == 0
    report = repo / "site/reports" / cli._reports_version() / "mini"
    model = json.loads((report / "compiler.json").read_text())
    assert model["root"] == "installed/mini"
    assert len(model["graphs"]) == 5 and model["issues"] == []
    assert (report / "compiler.html").is_file()
    assert not (source / "site").exists()


def test_compile_prefers_local_profile_over_installed(tmp_path, monkeypatch):
    source = tmp_path / "local"
    shutil.copytree(FIXTURE, source)
    monkeypatch.setattr(cli.plugins, "registry", lambda: {"mini": tmp_path / "missing"})
    assert cli.compile_profile("mini", source) == 0
    assert (source / "site/reports" / cli._reports_version() / "mini/compiler.html").is_file()


def test_non_formula_value_sets_discover_only_the_selected_transactions(tmp_path):
    (tmp_path / "profile.toml").write_text('name = "sample"\n')
    (tmp_path / "roles.toml").write_text('[roles]\ndev = "roles/dev.md"\n')
    (tmp_path / "roles").mkdir()
    (tmp_path / "roles/dev.md").write_text("developer")
    (tmp_path / "templates").mkdir()
    (tmp_path / "templates/single.md.j2").write_text(
        "---\nrequired_variables: []\nmetadata:\n  examples:\n    default: {}\n---\nplain message\n"
    )
    (tmp_path / "templates/branch.md.j2").write_text(
        "---\nrequired_variables: [fixes]\nmetadata:\n  examples:\n"
        "    clean: {fixes: false}\n    with_fixes: {fixes: true}\n---\n"
        "{% if fixes %}`bd create fix -l stage:fix`{% else %}`bd create review -l stage:review`{% endif %}\n"
    )
    model = transaction_compiler.compile_transactions(tmp_path)
    assert model["issues"] == []
    graph = next(g for g in model["link"]["templates"] if g["path"] == "templates/branch.md.j2")
    branches = {b["name"]: b for b in graph["branches"]}
    assert branches["clean"]["condition"] == "fixes=false"
    assert branches["with_fixes"]["condition"] == "fixes=true"
    assert {e["to"] for e in branches["clean"]["edges"]} == {"bead:review"}
    assert {e["to"] for e in branches["with_fixes"]["edges"]} == {"bead:fix"}
    assert not any(t["path"] == "templates/single.md.j2" for t in model["link"]["templates"])
    assert cli.compile_profile("sample", tmp_path) == 0
    page = (tmp_path / "site/reports" / cli._reports_version() / "sample/compiler.html").read_text()
    value_sets = page.split("<h2>Branches by template values</h2>", 1)[1]
    assert "templates/single.md.j2" not in value_sets
    summaries = re.findall(r"<summary>(.*?)</summary>", page)
    assert 'fixes=false <span style="color:#777">(clean)</span>' in summaries
    assert 'fixes=true <span style="color:#777">(with_fixes)</span>' in summaries


@pytest.mark.parametrize(
    ("request_path", "name"),
    [("<some-wave>.request.json", "some-wave"), ("<some-wave.request.json>", "some-wave"), ("x.request.json", "x")],
)
def test_request_names_resolve_formula_from_pour(tmp_path, request_path, name):
    (tmp_path / "profile.toml").write_text('name = "sample"\n')
    (tmp_path / "roles.toml").write_text('[roles]\ndev = "roles/dev.md"\n')
    (tmp_path / "roles").mkdir()
    (tmp_path / "roles/dev.md").write_text(f"```sh\nsc-compose bead pour --request {request_path}\n```\n")
    model = transaction_compiler.compile_transactions(tmp_path)
    assert [edge["to"] for edge in model["edges"] if edge["rel"] == "POURS"] == [f"formula:{name}.formula.toml.j2"]
    assert not [issue for issue in model["issues"] if issue["status"] == "UNNAMED POUR"]


def test_unnamed_pour_reports_one_issue(tmp_path):
    (tmp_path / "profile.toml").write_text('name = "sample"\n')
    (tmp_path / "roles.toml").write_text('[roles]\ndev = "roles/dev.md"\n')
    (tmp_path / "roles").mkdir()
    (tmp_path / "roles/dev.md").write_text("```sh\nsc-compose bead pour --request payload.json\n```\n")
    model = transaction_compiler.compile_transactions(tmp_path)
    assert sum(issue["status"] == "UNNAMED POUR" for issue in model["issues"]) == 1


@pytest.mark.parametrize("template", ["finding-bead.json.j2", '"$KIT/finding-bead.json.j2"'])
def test_kit_bead_render_produces_its_bead_type(tmp_path, template):
    (tmp_path / "profile.toml").write_text('name = "sample"\n')
    (tmp_path / "roles.toml").write_text('[roles]\ndev = "roles/dev.md"\n')
    (tmp_path / "roles").mkdir()
    (tmp_path / "roles/dev.md").write_text(
        f'```bash\nsc-compose render --root "$KIT" --file {template} --var-file v.json --strict\n'
        "bd list -l stage:finding --json\n```\n"
    )
    model = transaction_compiler.compile_transactions(tmp_path)
    assert model["issues"] == []
    assert any(e["rel"] == "PRODUCES" and e["to"] == "bead:finding" for e in model["edges"])


def test_installed_profiles_compile_shared_base_and_wheel_templates(tmp_path, monkeypatch):
    """ADR-ABD-0008: peer profiles resolve one file-only base and its supplied roles."""
    registry = {}
    formula = """---
name: work
version: 1.0.0
description: Shared work
format: toml
metadata:
  examples:
    default: {}
---
formula = "work"
type = "workflow"
[[steps]]
id = "one"
assignee = "worker"
labels = ["stage:work"]
[steps.metadata]
template = "references/task.xml.j2"
"""
    template = """---
name: task
version: 1.0.0
description: Work assignment
format: markdown
metadata:
  examples:
    default: {}
---
Work.
"""
    for name in ("alpha", "beta"):
        package = tmp_path / f"package-{name}"
        root = package / "assets"
        skill = root / "skills" / name
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text(f"# {name}\n")
        (root / "profile.toml").write_text(f'name = "{name}"\nbase = "common"\n')
        base = package / "bases/common/formulas"
        base.mkdir(parents=True)
        (base / "work.formula.toml.j2").write_text(formula)
        registry[name] = root
    owner = registry["alpha"]
    (owner / "roles").mkdir()
    (owner / "roles/worker.md").write_text("# Worker\n")
    (owner / "roles.toml").write_text('[roles]\nworker = "roles/worker.md"\n')
    (owner / "references").mkdir()
    (owner / "references/task.xml.j2").write_text(template)
    monkeypatch.setattr(cli.plugins, "registry", lambda: registry)
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / ".git").mkdir()
    for name in registry:
        assert cli.compile_profile(name, repo) == 0
        report = repo / "site/reports" / cli._reports_version() / name / "compiler.json"
        model = json.loads(report.read_text())
        assert "formulas/work.formula.toml.j2" in model["preprocess"]["files"]
        assert "references/task.xml.j2" in model["preprocess"]["files"]
        assert any(edge["to"] == "bead:work" for edge in model["edges"])
        assert not model["issues"]
    # A profile-specific role map takes precedence over the shared base map,
    # matching the installer's profile role resolution.
    base = registry["alpha"].parent / "bases/common"
    (base / "roles.toml").write_text('[roles]\nother = "roles/other.md"\n')
    (base / "roles").mkdir()
    (base / "roles/other.md").write_text("# Other\n")
    assert cli.compile_profile("alpha", repo) == 0
    alpha_model = json.loads((repo / "site/reports" / cli._reports_version() / "alpha/compiler.json").read_text())
    assert {row["role"] for row in alpha_model["preprocess"]["roles"]} == {"worker"}
    own_references = registry["beta"] / "references"
    own_references.mkdir()
    (own_references / "task.xml.j2").write_text(template + "\n`bd list -l stage:missing --json`\n")
    assert cli.compile_profile("beta", repo) == 1
    assert cli.compile_profile("alpha", repo) == 0
    (own_references / "task.xml.j2").unlink()
    (owner / "references/task.xml.j2").write_text(template + "\n`bd list -l stage:missing --json`\n")
    assert cli.compile_profile("beta", repo) == 1
    model = json.loads((repo / "site/reports" / cli._reports_version() / "beta/compiler.json").read_text())
    assert any(issue["status"] == "MISSING TRANSACTION" for issue in model["issues"])
    (owner / "roles.toml").unlink()
    with pytest.raises(cli.plugins.ProfileUnavailable, match="no roles.toml"):
        cli.compile_profile("beta", repo)
    beta_base = registry["beta"].parent / "bases/common"
    (beta_base / "roles.toml").write_text('[roles]\nworker = "roles/base-worker.md"\n')
    (beta_base / "roles").mkdir()
    (beta_base / "roles/base-worker.md").write_text("# Base worker\n")
    (own_references / "task.xml.j2").write_text(template)
    assert cli.compile_profile("beta", repo) == 0
    beta_model = json.loads((repo / "site/reports" / cli._reports_version() / "beta/compiler.json").read_text())
    assert beta_model["preprocess"]["roles"][0]["file"] == "roles/base-worker.md"
