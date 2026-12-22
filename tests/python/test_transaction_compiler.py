"""Acceptance checks for the transaction compiler and its language boundary."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest
from atm_bd import cli
from atm_bd.compiler import transaction_compiler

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


def _install_fixture(source: Path, repo: Path, monkeypatch, name: str = "mini") -> None:
    from types import SimpleNamespace

    from atm_bd import plugins

    package = repo / "fixture-package"
    shutil.copytree(source, package)
    shutil.copy2(package / "profile.toml", package / "skills" / name / "profile.toml")
    assets = package / "assets"
    assets.mkdir()
    shutil.copy2(package / "profile.toml", assets / "profile.toml")
    shutil.copy2(package / "roles.toml", assets / "roles.toml")
    shutil.copytree(package / "skills" / name, assets / "skills" / name)
    scripts = assets / "skills" / name / "scripts"
    monkeypatch.setattr(plugins, "registry", lambda: {name: package})
    monkeypatch.setattr(plugins, "entry_points", lambda **_kwargs: [])
    from atm_bd.profile import CoreProfile

    monkeypatch.setattr(plugins, "resolve", lambda *_args: CoreProfile())
    monkeypatch.setattr(
        plugins,
        "distribution",
        lambda _name: SimpleNamespace(metadata={"Name": "atm-bd"}, version="test"),
    )
    monkeypatch.setattr(cli, "_runtime_route_root", lambda _name, _repo: scripts)
    plugins.install(name, repo)
    plugins.record_install(repo, name, "0.0.1", bead_prefix="test")


def _run_profile(root: Path, tmp_path: Path, monkeypatch, target_name: str = "source") -> dict:
    target = tmp_path / target_name
    target.mkdir()
    (target / ".git").mkdir()
    _install_fixture(root, target, monkeypatch)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("ATM_HOME", str(tmp_path))
    assert cli.compile_profile("mini", target) == 0
    report = target / "site/reports" / cli._reports_version(target) / "mini"
    page = (report / "compiler.html").read_text()
    assert page.index("Files to scan") < page.index("Fact counts") < page.index("digraph G")
    assert "<iframe" not in page and not list(report.glob("stage*"))
    return json.loads((report / "compiler.json").read_text())


def test_mini_profile(tmp_path, monkeypatch, capsys):
    model = _run_profile(FIXTURE, tmp_path, monkeypatch)
    assert len(model["edges"]) == 48
    assert len(model["graphs"]) == 5
    assert model["issues"] == []
    assert model["root"] == "installed/mini"
    assert not any(t["path"] == "formulas/phase-end.formula.toml.j2" for t in model["link"]["templates"])
    value_sets = (
        (tmp_path / "source/site/reports" / cli._reports_version(tmp_path / "source") / "mini/compiler.html")
        .read_text()
        .split("<h2>Branches by template values</h2>", 1)[1]
    )
    assert "formulas/phase-end.formula.toml.j2" not in value_sets
    source = tmp_path / "source"
    (source / "test_poison.py").write_text('match stage:\n    case "stage:other": pass\n')
    (source / "tests").mkdir()
    (source / "tests" / "noise.j2").write_text("`bd create x -l stage:other`\n")
    assert cli.compile_profile("mini", source) == 0
    hook = source / "fixture-package/task_close_impl.py"
    hook.write_text(hook.read_text().replace(' | "stage:plan"', ""))
    # Undeclared implementation case literals no longer drive the compiler.
    assert cli.compile_profile("mini", source) == 0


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
    target.mkdir()
    _install_fixture(FIXTURE, target, monkeypatch)
    (tmp_path / ".git").mkdir()
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("ATM_HOME", str(tmp_path))
    assert cli.compile_profile("mini", target) == 0
    page = (target / "site/reports" / cli._reports_version(target) / "mini/compiler.html").read_text()
    assert page.count('<pre class="dot"') >= 5 and "viz-standalone" in page
    assert "agent\\nplanner" in page and "{ rank=same;" in page and "{ rank=sink;" in page
    assert ".claude/references/" not in page and "installed/mini" in page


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
    repo = tmp_path / "repo"
    repo.mkdir()
    _install_fixture(FIXTURE, repo, monkeypatch)
    assert cli.compile_profile("mini", repo) == 1
    assert "SC-COMPOSE MISSING" in capsys.readouterr().err


def test_compile_reads_the_installed_profile_and_ignores_source_poison(tmp_path, monkeypatch):
    """REQ-ABD-0047: load the selected runtime manifest without a harness manifest copy."""
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("ATM_HOME", str(tmp_path / "atm-home"))
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / ".git").mkdir()
    _install_fixture(FIXTURE, repo, monkeypatch)
    (repo / ".claude/skills/mini/profile.toml").unlink()
    (repo / "profile.toml").write_text("invalid python (")
    (repo / "plugins").mkdir()
    (repo / "plugins/mini").mkdir()
    (repo / "plugins/mini/profile.toml").write_text("invalid python (")
    assert cli.compile_profile("mini", repo) == 0
    report = repo / "site/reports" / cli._reports_version(repo) / "mini"
    model = json.loads((report / "compiler.json").read_text())
    assert model["root"] == "installed/mini"
    assert len(model["graphs"]) == 5 and model["issues"] == []
    assert (report / "compiler.html").is_file()
    assert not (repo / "fixture-package/site").exists()


def test_compile_refuses_missing_runtime_profile_manifest(tmp_path, monkeypatch, capsys):
    repo = tmp_path / "repo"
    repo.mkdir()
    _install_fixture(FIXTURE, repo, monkeypatch)
    (repo / "fixture-package/assets/profile.toml").unlink()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    monkeypatch.chdir(repo)

    assert cli.main(["compile", "mini"]) == 1
    error = capsys.readouterr().err
    assert "PLUGIN_UNAVAILABLE" in error
    assert "profile.toml is missing from the selected profile environment" in error
    assert "run `atm-bd install mini`" in error


def test_compile_discovers_close_routes_outside_exec_stub(tmp_path, monkeypatch):
    """Declared routes replace scans of the implementation's match cases."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _install_fixture(FIXTURE, repo, monkeypatch)
    manifest = repo / "fixture-package/assets/profile.toml"
    manifest.write_text(
        manifest.read_text()
        + """
[[routes]]
hook = "task.close"
types = ["dev-close"]
model = "atm_bd.models.route_contract:PhaseVars"
script = "scripts/task.close.py"
stages = ["stage:dev"]
"""
    )
    scripts = repo / "fixture-package/assets/skills/mini/scripts"
    (scripts / "task.close.py").write_text("def run(req, variables, beads): pass\n")
    assert cli.compile_profile("mini", repo) == 0
    report = repo / "site/reports" / cli._reports_version(repo) / "mini/compiler.json"
    model = json.loads(report.read_text())
    assert model["link"]["task_close_routes"] == ["dev"]
    assert any(
        edge["to"] == "hook:task.close" and edge["ev"] == "profile.toml route dev-close" for edge in model["edges"]
    )
    assert not any(issue["status"] == "NO-HANDLER" for issue in model["issues"])


def test_compile_and_lint_check_the_same_recorded_agent_references(tmp_path, monkeypatch):
    import hashlib

    import tomlkit
    from atm_bd import lint

    repo = tmp_path / "repo"
    repo.mkdir()
    _install_fixture(FIXTURE, repo, monkeypatch)
    rel = ".codex/agents/check.md"
    agent = repo / rel
    agent.parent.mkdir(parents=True)
    content = "[missing](not-installed.md)\n"
    agent.write_text(content)
    record = repo / ".atm-bd/installed.toml"
    document = tomlkit.parse(record.read_text())
    manifest = document["atm-bd"]["plugins"]["mini"]
    manifest["files"].append(rel)
    manifest["sha256"][rel] = hashlib.sha256(content.encode()).hexdigest()
    record.write_text(tomlkit.dumps(document))

    assert cli.compile_profile("mini", repo) == 1
    compiler = json.loads((repo / "site/reports" / cli._reports_version(repo) / "mini/compiler.json").read_text())
    lint_findings = lint.lint(repo, "mini")
    assert len(compiler["issues"]) == len(lint_findings)
    assert any("not-installed.md: not found" in finding for finding in lint_findings)


def test_compile_refuses_source_and_package_fallbacks(tmp_path, monkeypatch, capsys):
    source = tmp_path / "local"
    source.mkdir()
    _install_fixture(FIXTURE, source, monkeypatch)
    monkeypatch.setattr(cli.plugins, "registry", lambda: {"mini": FIXTURE})
    monkeypatch.setattr(
        cli,
        "_runtime_route_root",
        lambda _name, _repo: (_ for _ in ()).throw(
            cli.CommandFailure("PROFILE_ENVIRONMENT_INVALID: run `atm-bd install mini 1.2.3`")
        ),
    )
    subprocess.run(["git", "init", "-q", str(source)], check=True)
    monkeypatch.chdir(source)
    assert cli.main(["compile", "mini"]) == 1
    error = capsys.readouterr().err
    assert "PROFILE_ENVIRONMENT_INVALID" in error
    assert "run `atm-bd install mini 1.2.3`" in error


def test_runtime_routes_use_the_selected_profile_environment(tmp_path, monkeypatch):
    from types import SimpleNamespace

    repo = tmp_path / "repo"
    skill = repo / ".claude/skills/mini/SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("---\nversion: 1.2.3\n---\n")
    site = tmp_path / "selected-env/lib/python3.11/site-packages"
    runtime = site / "mini_profile/assets/skills/mini/scripts"
    runtime.mkdir(parents=True)
    selected_python = tmp_path / "selected-env/bin/python"
    selected_python.parent.mkdir()
    selected_python.touch()
    entry = SimpleNamespace(group="atm_bd.plugins", name="mini", value="mini_profile:Profile")
    monkeypatch.setattr(
        cli.venvs, "distribution", lambda _name: SimpleNamespace(metadata={"Name": "atm-bd"}, entry_points=[entry])
    )
    monkeypatch.setattr(
        cli.venvs,
        "environment",
        lambda _name, version: tmp_path / "selected-env" if version == "1.2.3" else pytest.fail(version),
    )
    monkeypatch.setattr(cli.venvs, "_matches", lambda python, _name, _version: python.is_file())
    assert cli._runtime_route_root("mini", repo) == runtime
    selected_python.unlink()
    with pytest.raises(cli.CommandFailure) as error:
        cli._runtime_route_root("mini", repo)
    assert "PROFILE_ENVIRONMENT_INVALID" in str(error.value)
    assert "run `atm-bd install mini 1.2.3`" in str(error.value)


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


def test_declared_routes_report_invalid_models_scripts_and_duplicate_keys(tmp_path):
    from atm_bd.compiler.transaction_compiler import compile_transactions

    (tmp_path / "roles.toml").write_text("[roles]\n")
    (tmp_path / "profile.toml").write_text("""name = "test"
[[routes]]
hook = "task.close"
types = ["dev-close"]
model = "missing_route_model:Vars"
script = "scripts/missing.py"
[[routes]]
hook = "task.close"
types = ["dev-close"]
model = "atm_bd.models.route_contract:PhaseVars"
script = "scripts/missing.py"
""")
    issues = compile_transactions(tmp_path)["issues"]
    assert {issue["status"] for issue in issues} >= {"MODEL INVALID", "SCRIPT MISSING", "DUPLICATE ROUTE"}


def test_template_examples_reports_a_returned_sc_error_on_sc_compose_1_10(monkeypatch):
    # sc-compose 1.10 returns ScError instead of raising (arch-comp@sc-compose, owner go-ahead 2026-12-21).
    import sc_compose
    from atm_bd.compiler import transaction_compiler

    class ScError:
        code, message = "ERR_PARSE", "bad front matter"

    monkeypatch.setattr(sc_compose, "ScError", ScError, raising=False)
    monkeypatch.setattr(sc_compose, "parse_template_document", lambda _text: ScError())
    with pytest.raises(TypeError, match="ERR_PARSE: bad front matter"):
        transaction_compiler._template_examples("x", required=True)
