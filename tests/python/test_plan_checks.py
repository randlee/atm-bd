"""Live-graph checks driven by deterministic bead and roster inputs."""

import json
from pathlib import Path

import pytest
from atm_bd import bd, cron_errors
from atm_bd import profile as profile_module
from atm_bd.models.beads import validate_phase


def complete_rows(rows):
    for row in rows:
        row.setdefault("title", "fixture")
        row.setdefault("status", "open")
        row.setdefault("labels", [])
        row.setdefault("metadata", {}).setdefault("phase", "p")
    return rows


from atm_bd.plan.plan_checks import PlanChecks
from atm_bd.profile import CoreProfile


def check_graph(phase, settings, beads, branch, reviewers=()):
    graph = {
        "nodes": [{"id": bead["id"]} for bead in beads if isinstance(bead, dict) and isinstance(bead.get("id"), str)],
        "edges": [
            {"from": bead["id"], "to": dep.get("depends_on_id") or dep.get("id"), "type": "blocks"}
            for bead in beads
            if isinstance(bead, dict) and isinstance(bead.get("id"), str)
            for dep in bead.get("dependencies") or []
            if isinstance(dep, dict) and dep.get("type", dep.get("dependency_type")) == "blocks"
        ],
    }
    checks = PlanChecks(
        phase,
        settings,
        beads,
        branch,
        list(reviewers),
        graph,
        settings.get("container_stage", "sprint"),
        Path("."),
        "",
        [],
        [],
    )
    profile = CoreProfile()
    return (
        profile.plan_checks["model"](checks)
        + profile.plan_checks["branch"](checks)
        + profile.plan_checks["stack"](checks)
        + profile.plan_checks["reviewers"](checks)
    )


def test_phase_graph_and_reviewers():
    root = {"id": "x-phase-a", "metadata": {"phase": "a", "integration_branch": "integration"}}
    stack = {
        "id": "x-phase-a.stack",
        "parent": "x-phase-a",
        "metadata": {"trunk": "integration", "stack_number": None, "layers": []},
    }
    first = {"id": "x-a-1", "parent": "x-phase-a", "labels": ["phase-a", "stage:sprint"]}
    second = {
        "id": "x-a-2",
        "parent": "x-phase-a",
        "labels": ["phase-a", "stage:sprint"],
        "dependencies": [{"type": "blocks", "depends_on_id": "x-a-1"}],
    }
    qa = {"id": "qa", "status": "open", "labels": ["phase-a", "stage:qa"], "metadata": {"reviewers_round1": ["qa"]}}
    for bead in (first, second):
        bead.update(
            description="Work",
            acceptance_criteria="Done",
            metadata={
                "branch": "feature/x",
                "worktree": "/tmp/work",
                "pr_target": "integration",
                "difficulty": "normal",
                "requirements": ["NONE"],
                "adrs": ["NONE"],
            },
        )
    beads = [root, stack, first, second, qa]
    settings = {"root": "x-phase-a"}
    assert check_graph("a", settings, beads, "integration", ["qa"]) == []
    first["dependencies"] = [{"type": "blocks", "depends_on_id": "x-a-2"}]
    qa["metadata"]["reviewers_round1"] = ["missing"]
    issues = check_graph("a", settings, beads, "integration", ["qa"])
    assert any("cycle" in issue for issue in issues)
    assert any("not on the roster" in issue for issue in issues)


def test_profile_container_stage_and_non_qa_review():
    root = {"id": "r", "metadata": {"phase": "p", "integration_branch": "main"}}
    stack = {"id": "r.stack", "parent": "r", "metadata": {"trunk": "main", "stack_number": None, "layers": []}}
    wave = {"id": "w", "parent": "wrong", "status": "closed", "labels": ["phase-p", "stage:wave"]}
    review = {"id": "review", "status": "open", "labels": ["phase-p", "stage:review"]}
    settings = {"root": "r", "container_stage": "wave"}
    errors = check_graph("p", settings, [root, stack, wave, review], "main")
    assert errors == ["w: container is not a child of r"]


def test_graph_refuses_unknown_blocker_and_missing_stack():
    root = {"id": "r", "metadata": {"phase": "p", "integration_branch": "main"}}
    task = {"id": "task", "labels": ["phase-p"], "dependencies": [{"dependency_type": "blocks", "id": "lost"}]}
    errors = check_graph("p", {"root": "r"}, [root, task], "main")
    assert any("stack ledger" in error for error in errors)
    assert any("unknown blocker lost" in error for error in errors)


def test_verify_ignores_a_child_outside_the_phase_root(tmp_path, monkeypatch, capsys):
    from types import SimpleNamespace

    from atm_bd import cli

    root = {
        "id": "x-phase-p",
        "issue_type": "epic",
        "labels": ["phase-p", "stage:root"],
        "metadata": {"phase": "p", "integration_branch": "main"},
    }
    child = {"id": "wrong", "parent": root["id"], "issue_type": "gate", "labels": ["phase-p"]}
    complete_rows([root, child])
    config = SimpleNamespace(phase="p", plugin=SimpleNamespace(profile="stub"))
    loaded = SimpleNamespace(context=SimpleNamespace(beads_repo=tmp_path), config=config)
    monkeypatch.setattr(cli, "_load", lambda *_: loaded)
    monkeypatch.setattr(cli.phase, "_raw", lambda *_: {"root": root["id"]})
    monkeypatch.setattr(cli.Bd, "phase", lambda *_args, **_kwargs: [root, child])
    monkeypatch.setattr(cli, "_preflight", lambda *_args, **_kwargs: None)

    with pytest.raises(cli.CommandFailure, match="no non-root beads selected"):
        cli.verify("p", cwd=tmp_path)

    assert "wrong" in capsys.readouterr().err


def test_verify_rejects_malformed_live_bead_with_model_field_error(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from atm_bd import cli, cron_errors

    root = {"id": "x-phase-p", "issue_type": "epic", "metadata": {"difficulty": "invalid"}}
    config = SimpleNamespace(phase="p", plugin=SimpleNamespace(profile="stub"))
    loaded = SimpleNamespace(context=SimpleNamespace(beads_repo=tmp_path), config=config)
    monkeypatch.setattr(cli, "_load", lambda *_: loaded)
    monkeypatch.setattr(cli.phase, "_raw", lambda *_: {"root": root["id"]})
    monkeypatch.setattr(cli.Bd, "phase", lambda *_args, **_kwargs: [root])
    monkeypatch.setattr(cli, "_preflight", lambda *_args, **_kwargs: None)

    with pytest.raises(cron_errors.CommandFailure, match=r"PHASE_BEADS_INVALID: .*x-phase-p: metadata.difficulty"):
        cli.verify("p", cwd=tmp_path)


def test_validate_plan_ignores_a_child_outside_the_phase_root(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from atm_bd import cli

    root = {
        "id": "x-phase-p",
        "issue_type": "epic",
        "labels": ["phase-p", "stage:root"],
        "metadata": {"phase": "p", "integration_branch": "main"},
    }
    child = {"id": "wrong", "parent": root["id"], "issue_type": "gate", "labels": ["phase-p"]}
    complete_rows([root, child])
    (tmp_path / ".atm-bd").mkdir()
    (tmp_path / ".atm-bd" / "phase-p.toml").write_text(
        'phase = "p"\nteam = "team"\nroot = "x-phase-p"\nplan = "phase.jsonl"\n'
    )
    plan = tmp_path / "phase.jsonl"
    plan.with_suffix(".beads.jsonl").write_text(json.dumps(root) + "\n" + json.dumps(child) + "\n")
    loaded = SimpleNamespace(profile=SimpleNamespace(validate_plan=lambda *_: []), context=SimpleNamespace())
    monkeypatch.setattr(cli, "_load", lambda *_: loaded)

    with pytest.raises(cli.CommandFailure, match="no non-root beads selected"):
        cli.verify("p", cwd=tmp_path, plan=plan.relative_to(tmp_path))


def test_validate_plan_skips_models_for_closed_pre_model_phase(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from atm_bd import cli

    root = {
        "id": "old-phase-c",
        "status": "closed",
        "issue_type": "epic",
        "labels": ["phase-c", "stage:root"],
        "metadata": {"phase": "c", "integration_branch": "integrate/phase-c"},
    }
    legacy = {"id": "legacy", "status": "open", "labels": ["phase-c", "stage:sprint"], "metadata": {}}
    (tmp_path / ".atm-bd").mkdir()
    (tmp_path / ".atm-bd" / "phase-c.toml").write_text('phase = "c"\nteam = "team"\nroot = "old-phase-c"\n')
    plan = tmp_path / "phase-c.jsonl"
    plan.with_suffix(".beads.jsonl").write_text(json.dumps(root) + "\n" + json.dumps(legacy) + "\n")
    loaded = SimpleNamespace(profile=SimpleNamespace(validate_plan=lambda *_: []), context=SimpleNamespace())
    monkeypatch.setattr(cli, "_load", lambda *_: loaded)
    monkeypatch.setattr(cli.phase, "_raw", lambda *_: {"root": root["id"], "plan": "phase-c.jsonl"})

    cli.verify("c", cwd=tmp_path, plan=plan.relative_to(tmp_path))


@pytest.mark.parametrize("export", [False, True])
def test_verify_explicit_plan_from_outside_repository_uses_that_plan(tmp_path, monkeypatch, capsys, export):
    import subprocess

    from atm_bd import cli

    repo = tmp_path / "primary"
    (repo / ".atm-bd").mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    (repo / ".atm-bd/phase-p.toml").write_text(
        'phase = "p"\nteam = "team"\nphase-lead = "lead"\nintegration_branch = "main"\n'
        'root = "x-phase-p"\nplan = "plans/phase-p/phase-p.jsonl"\n[plugin]\nprofile = "stub"\n'
    )
    plan = repo / ("plans/phase-p/phase-p.beads.jsonl" if export else "plans/phase-p/phase-p.jsonl")
    plan.parent.mkdir(parents=True)
    rows = [{"id": "x-phase-p", "status": "closed"}, {"id": "explicit-plan-row"}]
    (plan if export else plan.with_suffix(".beads.jsonl")).write_text("".join(json.dumps(row) + "\n" for row in rows))
    if not export:
        plan.write_text('{"sprint":"test"}\n')
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    observed = []

    class Profile:
        def validate_plan(self, ctx, beads):
            observed.append((ctx.beads_repo, beads))
            return []

    monkeypatch.setattr(cli.plugins, "resolve", lambda *_: Profile())
    monkeypatch.setattr(cli.plugins, "registry", lambda: {"stub": repo})
    monkeypatch.setattr(cli.Bd, "phase", lambda *_args, **_kwargs: pytest.fail("must use the explicit plan"))
    monkeypatch.chdir(outside)
    argv = ["verify", "--phase", "p", "--plan", str(plan)]
    assert cli.main(argv) == 0, capsys.readouterr().err
    assert observed == [(repo, rows)]
    assert "phase p: valid" in capsys.readouterr().out


def test_verify_live_from_outside_repository_uses_explicit_repo(tmp_path, monkeypatch, capsys):
    from atm_bd import cli

    repo = tmp_path / "primary"
    (repo / ".atm-bd").mkdir(parents=True)
    (repo / ".atm-bd/phase-p.toml").write_text(
        'phase = "p"\nteam = "team"\nphase-lead = "lead"\nintegration_branch = "main"\n'
        'root = "x-phase-p"\n[plugin]\nprofile = "stub"\n'
    )
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    observed = []
    monkeypatch.setattr(cli.plugins, "resolve", lambda *_: object())
    monkeypatch.setattr(cli.plugins, "registry", lambda: {"stub": repo})
    monkeypatch.setattr(cli.Bd, "phase", lambda self, *_args, **_kwargs: observed.append(self.cwd) or [])
    monkeypatch.setattr(cli, "_validate_bead_models", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(cli, "_preflight", lambda loaded, **_kwargs: observed.append(loaded.context.beads_repo))
    monkeypatch.chdir(outside)
    assert cli.main(["verify", "--phase", "p", "--repo", str(repo)]) == 0, capsys.readouterr().err
    assert observed == [repo, repo]
    assert "phase p: valid" in capsys.readouterr().out


@pytest.mark.parametrize("case", ["missing_phase", "wrong_plan", "missing_export"])
def test_verify_plan_refuses_missing_phase_or_mismatched_plan(tmp_path, monkeypatch, capsys, case):
    import subprocess

    from atm_bd import cli

    repo = tmp_path / "worktree"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    plan = repo / ("plans/phase-p.jsonl" if case == "missing_export" else "plans/phase-p.beads.jsonl")
    plan.parent.mkdir()
    plan.write_text("")
    if case != "missing_phase":
        (repo / ".atm-bd").mkdir()
        configured = "plans/phase-p.jsonl" if case == "missing_export" else "plans/other.jsonl"
        (repo / ".atm-bd/phase-p.toml").write_text(
            'phase = "p"\nteam = "team"\nphase-lead = "lead"\nintegration_branch = "main"\n'
            f'root = "x-phase-p"\nplan = "{configured}"\n[plugin]\nprofile = "stub"\n'
        )
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    monkeypatch.chdir(outside)
    monkeypatch.setattr(cli.plugins, "resolve", lambda *_: object())
    monkeypatch.setattr(cli.plugins, "registry", lambda: {"stub": repo})
    assert cli.main(["verify", "--phase", "p", "--plan", str(plan)]) == 1
    error = capsys.readouterr().err
    if case == "missing_phase":
        assert "PHASE_CONFIG_INVALID" in error and "Fix or restore the phase file" in error
    elif case == "wrong_plan":
        assert "PLAN_INPUT_INVALID" in error and "use" in error and "other.jsonl" in error
    else:
        assert "PLAN_INPUT_INVALID" in error and "run atm-bd plan-export --phase p" in error


def test_verify_plan_and_live_repo_are_mutually_exclusive(tmp_path, monkeypatch):
    from atm_bd import cli

    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit):
        cli.main(["verify", "--phase", "p", "--plan", "plan.jsonl", "--repo", str(tmp_path)])


@pytest.mark.parametrize("mode", ["live", "index", "export"])
def test_verify_explicit_worktree_reads_its_own_phase_file(tmp_path, monkeypatch, capsys, mode):
    import subprocess

    from atm_bd import cli

    repo, worktree = tmp_path / "primary", tmp_path / "sprint"
    (repo / ".atm-bd").mkdir(parents=True)
    config = (
        'phase = "p"\nteam = "team"\nphase-lead = "lead"\nintegration_branch = "main"\n'
        'root = "primary-root"\nplan = "plans/phase-p/phase-p.jsonl"\n[plugin]\nprofile = "stub"\n'
    )
    (repo / ".atm-bd/phase-p.toml").write_text(config)
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(["git", "-C", str(repo), "add", ".atm-bd/phase-p.toml"], check=True)
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=Test", "-c", "user.email=test@example.test", "commit", "-qm", "base"],
        check=True,
    )
    subprocess.run(["git", "-C", str(repo), "worktree", "add", "-qb", "sprint", str(worktree)], check=True)
    (worktree / ".atm-bd/phase-p.toml").write_text(config.replace("primary-root", "worktree-root"))
    observed = []

    class Profile(CoreProfile):
        def validate_plan(self, ctx, beads):
            observed.extend((ctx.beads_repo, beads))
            return super().validate_plan(ctx, beads)

    monkeypatch.setattr(cli.plugins, "resolve", lambda *_: Profile())
    monkeypatch.setattr(cli.plugins, "registry", lambda: {"stub": repo})
    monkeypatch.setattr(cli.Bd, "phase", lambda self, *_args, **_kwargs: observed.append(self.cwd) or [])
    monkeypatch.setattr(cli, "_validate_bead_models", lambda *_args, **kwargs: observed.append(kwargs["root"]))
    monkeypatch.setattr(cli, "_preflight", lambda *_args, **_kwargs: None)
    monkeypatch.chdir(repo)
    if mode != "live":
        plan = worktree / "plans/phase-p/phase-p.beads.jsonl"
        plan.parent.mkdir(parents=True)
        rows = [{"id": "worktree-root", "status": "closed"}]
        plan.write_text(json.dumps(rows[0]) + "\n")
        (plan.parent / "phase-p.jsonl").write_text('{"sprint":"worktree-only"}\n')
        monkeypatch.setattr(CoreProfile, "plan_checks", {"index": lambda checks: observed.append(checks.index) or []})
        outside = tmp_path / "outside"
        outside.mkdir()
        monkeypatch.chdir(outside)
        argv = ["verify", "--phase", "p", "--plan", str(plan if mode == "export" else plan.with_name("phase-p.jsonl"))]
    else:
        argv = ["verify", "--phase", "p", "--repo", str(worktree)]
    assert cli.main(argv) == 0, capsys.readouterr().err
    assert observed == (
        ["worktree-root", worktree, rows, [{"sprint": "worktree-only"}]]
        if mode != "live"
        else [worktree, "worktree-root"]
    )


def test_verify_skips_models_for_closed_live_root_with_open_legacy_child(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from atm_bd import cli

    root = {"id": "old-phase-c", "status": "closed", "labels": ["phase-c", "stage:root"], "metadata": {}}
    legacy = {"id": "legacy", "status": "open", "labels": ["phase-c", "stage:sprint"], "metadata": {}}
    config = SimpleNamespace(phase="c", plugin=SimpleNamespace(profile="stub"))
    loaded = SimpleNamespace(context=SimpleNamespace(beads_repo=tmp_path), config=config)
    monkeypatch.setattr(cli, "_load", lambda *_: loaded)
    monkeypatch.setattr(cli.phase, "_raw", lambda *_: {"root": root["id"]})
    monkeypatch.setattr(cli.Bd, "phase", lambda *_args, **_kwargs: [root, legacy])
    monkeypatch.setattr(cli, "_preflight", lambda *_args, **_kwargs: None)

    cli.verify("c", cwd=tmp_path)


def test_validate_plan_checks_models_when_root_has_no_phase_marker(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from atm_bd import cli, cron_errors

    root = {
        "id": "custom-root",
        "status": "open",
        "issue_type": "epic",
        "labels": ["phase-p", "stage:root"],
        "metadata": {"phase": "p", "integration_branch": "main"},
    }
    sprint = {
        "id": "custom-root.sprint",
        "status": "open",
        "parent": root["id"],
        "labels": ["phase-p", "stage:sprint"],
        "metadata": {"difficulty": "invalid"},
    }
    complete_rows([root])
    (tmp_path / ".atm-bd").mkdir()
    (tmp_path / ".atm-bd" / "phase-p.toml").write_text('phase = "p"\nteam = "team"\nroot = "custom-root"\n')
    plan = tmp_path / "phase-p.jsonl"
    plan.with_suffix(".beads.jsonl").write_text(json.dumps(root) + "\n" + json.dumps(sprint) + "\n")
    loaded = SimpleNamespace(profile=SimpleNamespace(validate_plan=lambda *_: []), context=SimpleNamespace())
    monkeypatch.setattr(cli, "_load", lambda *_: loaded)
    monkeypatch.setattr(cli.phase, "_raw", lambda *_: {"root": root["id"], "plan": "phase-p.jsonl"})

    with pytest.raises(
        cron_errors.CommandFailure, match=r"PHASE_BEADS_INVALID: custom-root.sprint: metadata.difficulty"
    ):
        cli.verify("p", cwd=tmp_path, plan=plan.relative_to(tmp_path))


def test_sprint_budget_keeps_closed_dev_and_excludes_fix_children():
    root = {
        "id": "x-phase-p",
        "status": "open",
        "labels": ["phase-p", "stage:root"],
        "metadata": {"integration_branch": "main"},
    }
    sprint = {
        "id": "x-phase-p-sprint",
        "status": "open",
        "parent": root["id"],
        "labels": ["phase-p", "stage:sprint"],
        "description": "## Deliverables\n1. Validate the budget.\n",
        "acceptance_criteria": "Budget matches its dev tasks.",
        "metadata": {
            "branch": "sprint/p",
            "worktree": "/tmp/p",
            "pr_target": "main",
            "difficulty": "normal",
            "requirements": ["REQ-TEST"],
            "adrs": ["ADR-TEST"],
            "line_budget": -21,
        },
    }
    dev = {
        "id": "x-phase-p-dev",
        "status": "closed",
        "parent": sprint["id"],
        "labels": ["phase-p", "stage:dev"],
        "metadata": {
            "branch": "dev/p",
            "worktree": "/tmp/dev-p",
            "pr_target": "main",
            "difficulty": "normal",
            "line_budget": -21,
        },
    }
    complete_rows([root, sprint, dev])
    assert validate_phase([root, sprint, dev]) == []

    dev["status"] = "open"
    fix = {
        "id": "x-phase-p-fix",
        "status": "open",
        "parent": sprint["id"],
        "labels": ["phase-p", "stage:fix"],
        "metadata": {
            "branch": "fix/p",
            "worktree": "/tmp/fix-p",
            "pr_target": "main",
            "difficulty": "normal",
            "line_budget": -49,
            "severity": "important",
            "reviewer": "reviewer",
            "found_at_commit": "abcdef0123456789",
            "finding_ref": "f1",
        },
    }
    complete_rows([fix])
    assert validate_phase([root, sprint, dev, fix]) == []


def test_validate_plan_preserves_phase_config_refusal(tmp_path, monkeypatch):
    import pytest
    from atm_bd import cli, cron_errors

    monkeypatch.setattr(
        cli,
        "_load",
        lambda *_: (_ for _ in ()).throw(cron_errors.CommandFailure("PHASE_CONFIG_INVALID: malformed phase file")),
    )

    with pytest.raises(cron_errors.CommandFailure, match="PHASE_CONFIG_INVALID: malformed phase file"):
        cli.verify("p", cwd=tmp_path, plan=Path("missing.jsonl"))


def test_malformed_phase_file_keeps_phase_config_refusal_in_both_modes(tmp_path):
    import pytest
    from atm_bd import cli, cron_errors

    phase_dir = tmp_path / ".atm-bd"
    phase_dir.mkdir()
    (phase_dir / "phase-p.toml").write_text("phase = [\n")
    for plan in (None, Path("plan.jsonl")):
        with pytest.raises(cron_errors.CommandFailure, match="PHASE_CONFIG_INVALID"):
            cli.verify("p", cwd=tmp_path, plan=plan)


def test_preflight_reads_live_beads_and_reports_invalid_reviewer(tmp_path, monkeypatch):
    import json
    import subprocess
    from types import SimpleNamespace

    import pytest
    from atm_bd import cli
    from atm_bd.plan import plan_graph

    monkeypatch.setattr(
        plan_graph.subprocess, "run", lambda *args, **kwargs: subprocess.CompletedProcess(args, 0, "", "")
    )
    root = {"id": "r", "metadata": {"phase": "p", "integration_branch": "main"}}
    stack = {"id": "r.stack", "parent": "r", "metadata": {"trunk": "main", "stack_number": None, "layers": []}}
    qa = {
        "id": "qa",
        "status": "open",
        "labels": ["phase-p", "stage:qa"],
        "metadata": {"reviewers_round1": ["unknown"]},
    }
    rows = [root, stack, qa]
    config = SimpleNamespace(
        phase="p", team="team", phase_lead="lead", integration_branch="main", plugin=SimpleNamespace(profile="test")
    )
    loaded = profile_module._Loaded(config, CoreProfile(), SimpleNamespace(beads_repo=tmp_path, config=config))
    (tmp_path / "plan.jsonl").write_text("")
    monkeypatch.setattr(
        cli.phase, "_raw", lambda _: {"root": "r", "plugin": {"root": "/worktree"}, "plan": "plan.jsonl"}
    )
    monkeypatch.setattr(plan_graph, "build_graph", lambda *_: {"index": [], "nodes": [], "edges": []})
    monkeypatch.setattr(cli.atm, "validate_phase_lead", lambda *_: None)
    monkeypatch.setattr(cli.atm, "_members", lambda *_: [{"name": "qa"}])
    calls = []

    def command(args, **_kwargs):
        calls.append(args)
        output = {"checks": []} if args[1] == "doctor" else rows
        return subprocess.CompletedProcess(args, 0, json.dumps(output), "")

    monkeypatch.setattr(bd.Bd, "run", lambda self, args, **kwargs: json.loads(command(["bd", *args]).stdout))
    with pytest.raises(cron_errors.CommandFailure, match="reviewers_round1"):
        cli._preflight(loaded, override=False, command="verify")
    assert sum("list" in args for args in calls) == 1  # verify makes one phase list
    qa["metadata"]["reviewers_round1"] = ["qa"]
    calls.clear()
    cli._preflight(loaded, override=False, command="start")
    assert sum("list" in args for args in calls) == 1  # start makes one phase list


def test_graph_export_is_reproducible_and_detects_drift(tmp_path):
    from atm_bd.plan.plan_graph import build_graph, export_graph, read_index

    beads = [
        {"id": "x-phase-p", "title": "Phase"},
        {"id": "x-p-1", "parent": "x-phase-p", "labels": ["stage:sprint"], "metadata": {"sprint": "p-1"}},
        {"id": "x-p-2", "parent": "x-phase-p", "labels": ["stage:sprint"], "metadata": {"sprint": "p-2"}},
        {"id": "b.work", "parent": "x-p-2", "dependencies": [{"dependency_type": "blocks", "id": "x-p-1"}]},
    ]
    graph = build_graph("x-phase-p", "sprint", beads)
    assert graph["index"] == [{"sprint": "p-1", "depends_on": []}, {"sprint": "p-2", "depends_on": ["p-1"]}]
    plan = "docs/plans/phase-p/phase-p.jsonl"
    index, dag = export_graph(tmp_path, "p", plan, graph)
    expected = index.read_bytes(), dag.read_bytes()
    export_graph(tmp_path, "p", plan, graph)
    assert (index.read_bytes(), dag.read_bytes()) == expected
    assert read_index(tmp_path, plan) == (graph["index"], [])
    index.write_text('{"sprint":"p-1"}\n')
    assert read_index(tmp_path, plan)[0] != graph["index"]


def test_graph_export_uses_configured_plan_location(tmp_path):
    from atm_bd.plan.plan_graph import build_graph, export_graph

    beads = [
        {"id": "x-phase-p", "title": "Phase"},
        {"id": "x-p-1", "parent": "x-phase-p", "labels": ["stage:sprint"], "metadata": {"sprint": "p-1"}},
    ]
    graph = build_graph("x-phase-p", "sprint", beads)
    plan = "docs/plans/phase-p/phase-p.jsonl"
    index, dag = export_graph(tmp_path, "p", plan, graph)

    assert index == tmp_path / plan
    assert dag == tmp_path / "docs/plans/phase-p/phase-p-dag.html"
    assert index.is_file()
    assert dag.is_file()


def test_graph_export_refuses_plan_outside_repository(tmp_path):
    import pytest
    from atm_bd.plan.plan_graph import build_graph, export_graph

    graph = build_graph("x-phase-p", "sprint", [{"id": "x-phase-p"}])

    with pytest.raises(ValueError, match="plan index must stay inside the repository"):
        export_graph(tmp_path, "p", "../phase-p.jsonl", graph)


def test_graph_export_refusal_explains_sprint_id_repair(tmp_path):
    import pytest
    from atm_bd.plan.plan_graph import build_graph, export_graph

    graph = build_graph(
        "x-phase-p",
        "sprint",
        [
            {"id": "x-phase-p", "title": "Phase"},
            {
                "id": "wrong-p-1",
                "parent": "x-phase-p",
                "labels": ["stage:sprint"],
                "metadata": {"sprint": "p-1"},
            },
        ],
    )

    with pytest.raises(ValueError) as error:
        export_graph(tmp_path, "p", "docs/plans/phase-p/phase-p.jsonl", graph)

    assert str(error.value) == ("container IDs must match <prefix>-<sprint>; run `bd rename <old-id> <new-id>`.")


def test_comparison_reads_committed_index_not_worktree(tmp_path):
    import subprocess

    from atm_bd.plan.plan_graph import build_graph, export_graph, read_index

    def git(*args):
        return subprocess.run(["git", *args], cwd=tmp_path, capture_output=True, text=True, check=True)

    git("init", "-q", "-b", "integration")
    graph = build_graph(
        "x-phase-p",
        "sprint",
        [
            {"id": "x-phase-p"},
            {"id": "x-p-1", "parent": "x-phase-p", "labels": ["stage:sprint"], "metadata": {"sprint": "p-1"}},
        ],
    )
    plan = "docs/plans/phase-p/phase-p.jsonl"
    index, _ = export_graph(tmp_path, "p", plan, graph)
    git("add", plan)
    git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "plan")
    index.write_text('{"sprint":"uncommitted"}\n')
    assert read_index(tmp_path, plan, "integration") == (graph["index"], [])
    assert read_index(tmp_path, plan)[0] != graph["index"]


def test_profile_overrides_named_plan_checks_and_container_stage(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from atm_bd import cli
    from atm_bd.plan import plan_graph

    called = []
    overrides = {}

    class CustomProfile(CoreProfile):
        container_stage = "wave"

    for name in CoreProfile.plan_checks:

        def override(checks, name=name):
            called.append((name, checks.stage))
            return []

        overrides[name] = override
    CustomProfile.plan_checks = overrides

    config = SimpleNamespace(
        phase="p", team="team", phase_lead="lead", integration_branch="main", plugin=SimpleNamespace(profile="test")
    )
    loaded = profile_module._Loaded(config, CustomProfile(), SimpleNamespace(beads_repo=tmp_path, config=config))
    monkeypatch.setattr(cli.phase, "_raw", lambda _: {"plugin": {}, "root": "r", "plan": "plan.jsonl"})
    monkeypatch.setattr(bd.Bd, "phase", lambda *_args, **_kwargs: [])
    monkeypatch.setattr(bd.Bd, "plan_beads", lambda *_args, **_kwargs: [])
    monkeypatch.setattr(cli.atm, "validate_phase_lead", lambda *_: None)
    monkeypatch.setattr(cli.atm, "_members", lambda *_: [{"name": "qa"}])
    monkeypatch.setattr(plan_graph, "read_index", lambda *_: ([], []))

    def graph(_root, stage, _rows):
        assert stage == "wave"
        return {"index": [], "nodes": [], "edges": []}

    monkeypatch.setattr(plan_graph, "build_graph", graph)
    monkeypatch.setattr(bd.Bd, "doctor", lambda self: {"checks": []})
    cli._preflight(loaded, override=False, command="verify")
    assert called == [(name, "wave") for name in CoreProfile.plan_checks]


def test_index_checks_can_be_overridden_independently(tmp_path):
    checks = PlanChecks(
        "p",
        {"root": "r"},
        [],
        "main",
        [],
        {"index": [{"sprint": "p-1", "depends_on": ["p-3"]}, {"sprint": "p-3", "depends_on": []}]},
        "sprint",
        tmp_path,
        "plan.jsonl",
        [{"sprint": "p-1", "depends_on": ["p-2"]}, {"sprint": "p-2", "depends_on": []}],
        [],
    )
    profile = CoreProfile()
    assert "p-2" in profile.plan_checks["index-missing"](checks)[0]
    assert "p-3" in profile.plan_checks["index-extra"](checks)[0]
    assert "p-1" in profile.plan_checks["index-dependencies"](checks)[0]
    no_missing = profile.plan_checks.copy()
    no_missing["index-missing"] = lambda _checks: []
    assert no_missing["index-missing"](checks) == []


def test_missing_or_unknown_profile_refusal_lists_installed_profiles(tmp_path, monkeypatch):
    import pytest
    from atm_bd import cli, plugins
    from atm_bd_types import ErrorId, Refusal

    monkeypatch.setattr(plugins, "specs", lambda: {"alpha": "a:Profile", "beta": "b:Profile"})
    monkeypatch.setattr(
        cli.phase, "load", lambda *_args, **_kwargs: Refusal(ErrorId.PHASE_CONFIG_INVALID, cause="missing profile")
    )
    monkeypatch.setattr(cli.phase, "_raw", lambda _: {"phase": "p", "plugin": {}})
    with pytest.raises(cron_errors.CommandFailure, match="installed profile: alpha, beta"):
        cli._config("p", tmp_path)
    with pytest.raises(plugins.ProfileUnavailable, match="Installed profiles: alpha, beta"):
        plugins.resolve("unknown")


def test_phase_bead_snapshot_excludes_unrelated_database(monkeypatch, tmp_path):
    import json
    import subprocess

    from atm_bd.plan.plan_graph import build_graph

    phase = [
        {"id": "phase", "title": "Phase"},
        {"id": "s1", "parent": "phase", "labels": ["stage:sprint"], "metadata": {"sprint": "s1"}},
        {"id": "s2", "parent": "phase", "labels": ["stage:sprint"], "metadata": {"sprint": "s2"}},
        {"id": "task", "parent": "s2", "dependencies": [{"dependency_type": "blocks", "id": "s1"}]},
    ]
    database = (
        phase + [{"id": f"unrelated-{n}"} for n in range(2000)] + [{"id": "anchor", "labels": ["phase-p", "anchor"]}]
    )
    for row in phase:
        row.setdefault("labels", []).append("phase-p")
    calls = []

    def fake_bd(args, **_kwargs):
        calls.append(args)
        assert args == [
            "bd",
            "--readonly",
            "list",
            "-l",
            "phase-p",
            "--exclude-label",
            "anchor",
            "--all",
            "-n",
            "0",
            "--json",
        ]
        result = [
            row for row in database if "phase-p" in row.get("labels", []) and "anchor" not in row.get("labels", [])
        ]
        return subprocess.CompletedProcess(args, 0, json.dumps(result), "")

    monkeypatch.setattr(bd.Bd, "run", lambda self, args, **kwargs: json.loads(fake_bd(["bd", *args]).stdout))
    scoped = bd.Bd(tmp_path).plan_beads("p")
    assert build_graph("phase", "sprint", scoped) == build_graph("phase", "sprint", database)
    assert len(calls) == 1


def test_phase_snapshot_fetches_only_referenced_closed_beads(monkeypatch, tmp_path):
    import json
    import subprocess

    root = {"id": "root"}
    task = {"id": "task", "parent": "root", "dependencies": [{"type": "blocks", "depends_on_id": "closed"}]}
    closed = {"id": "closed", "status": "closed"}
    calls = []

    def fake_bd(args, **_kwargs):
        calls.append(args)
        if args[1] == "--readonly":
            result = [root, task]
        else:
            assert args == [
                "bd",
                "list",
                "--id",
                "closed",
                "--status",
                "open,in_progress,hooked,blocked,deferred,pinned,closed",
                "-n",
                "0",
                "--json",
            ]
            result = [closed]
        return subprocess.CompletedProcess(args, 0, json.dumps(result), "")

    monkeypatch.setattr(bd.Bd, "run", lambda self, args, **kwargs: json.loads(fake_bd(["bd", *args]).stdout))
    assert bd.Bd(tmp_path).plan_beads("p") == [root, task, closed]
    assert len(calls) == 2


def test_preflight_skips_plan_checks_when_only_plugin_worktree_root_exists(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from atm_bd import cli

    config = SimpleNamespace(
        phase="y", team="team", phase_lead="lead", integration_branch="main", plugin=SimpleNamespace(profile="lite")
    )
    validated = []
    profile = SimpleNamespace(validate=lambda ctx: validated.append(ctx) or [], start=lambda _: [])
    loaded = profile_module._Loaded(config, profile, SimpleNamespace(beads_repo=tmp_path))
    monkeypatch.setattr(cli.phase, "_raw", lambda _: {"plugin": {"root": "/worktrees/phase-y"}})
    monkeypatch.setattr(cli.atm, "validate_phase_lead", lambda *_: None)
    monkeypatch.setattr(
        bd.Bd, "plan_beads", lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("unexpected plan check"))
    )
    monkeypatch.setenv("ATM_IDENTITY", "lead")
    monkeypatch.setattr(cli, "_config", lambda *_: (config, tmp_path))
    monkeypatch.setattr(cli, "_load_profile", lambda *_: loaded)
    monkeypatch.setattr(cli, "_load", lambda *_: loaded)
    monkeypatch.setattr(cli, "_run", lambda *_: None)
    cli.start("y", cwd=tmp_path)
    cli.verify("y", cwd=tmp_path)
    assert len(validated) == 2


def test_plan_export_requires_top_level_bead_root(tmp_path, monkeypatch):
    from types import SimpleNamespace

    import pytest
    from atm_bd import cli

    monkeypatch.setattr(cli, "_config", lambda *_: (object(), tmp_path))
    monkeypatch.setattr(cli, "_load_profile", lambda *_: SimpleNamespace(profile=SimpleNamespace()))
    phase = {"plugin": {"root": "/worktrees/phase-y"}, "plan": "docs/plans/phase-y/phase-y.jsonl"}
    monkeypatch.setattr(cli.phase, "_raw", lambda _: phase)
    monkeypatch.setattr(bd.Bd, "plan_beads", lambda *_args, **_kwargs: [])
    roots = []
    monkeypatch.setattr(cli, "build_graph", lambda root, *_: roots.append(root) or {})

    def export_graph(repo, phase_name, plan, graph):
        index = repo / plan
        index.parent.mkdir(parents=True)
        index.write_text("")
        dag = index.with_name(f"phase-{phase_name}-dag.html")
        dag.write_text("")
        return index, dag

    monkeypatch.setattr(cli, "export_graph", export_graph)
    with pytest.raises(cron_errors.CommandFailure, match="phase file needs root and plan"):
        cli.plan_export("y", cwd=tmp_path)
    assert not roots
    phase["root"] = "root-bead"
    cli.plan_export("y", cwd=tmp_path)
    assert roots == ["root-bead"]
    assert (tmp_path / "docs/plans/phase-y/phase-y.beads.jsonl").read_text() == ""


def test_verify_reads_closed_phase_beads_and_validates_stack_model(tmp_path, monkeypatch):
    import subprocess
    from types import SimpleNamespace

    from atm_bd import cli
    from atm_bd.plan import plan_graph

    config = SimpleNamespace(
        phase="p", team="team", phase_lead="lead", integration_branch="main", plugin=SimpleNamespace(profile="test")
    )
    loaded = profile_module._Loaded(config, CoreProfile(), SimpleNamespace(beads_repo=tmp_path, config=config))
    root = {
        "id": "x-phase-p",
        "issue_type": "epic",
        "labels": ["phase-p"],
        "metadata": {"phase": "p", "integration_branch": "main"},
    }
    dev = {
        "id": "x-phase-p.dev",
        "parent": root["id"],
        "issue_type": "task",
        "status": "closed",
        "labels": ["phase-p", "stage:dev"],
        "metadata": {
            "branch": "feature/dev",
            "worktree": "/tmp/dev",
            "pr_target": "main",
            "difficulty": "normal",
            "line_budget": 0,
        },
    }
    qa = {
        "id": "x-phase-p.qa",
        "parent": root["id"],
        "issue_type": "task",
        "status": "open",
        "labels": ["phase-p", "stage:qa"],
        "metadata": {
            "branch": "feature/qa",
            "worktree": "/tmp/qa",
            "pr_target": "main",
            "difficulty": "normal",
            "checked_bead": dev["id"],
            "round": 1,
            "reviewers_round1": ["qa"],
        },
        "dependencies": [{"dependency_type": "blocks", "id": "x-phase-p.dev"}],
    }
    stack = {
        "id": f"{root['id']}.stack",
        "parent": root["id"],
        "issue_type": "task",
        "labels": ["phase-p", "stage:stack"],
        "metadata": {"trunk": "main", "stack_number": None, "layers": []},
    }
    rows = complete_rows([root, dev, qa, stack])
    calls = []

    def run(self, args, **kwargs):
        calls.append(args)
        if "--readonly" in args:
            assert args == [
                "--readonly",
                "list",
                "-l",
                "phase-p",
                "--exclude-label",
                "anchor",
                "--all",
                "-n",
                "0",
                "--json",
            ]
            return rows
        if args[:2] == ["list", "--id"]:
            assert args[2] == stack["id"]
            return [stack]
        assert args == ["doctor", "--json"]
        return {"checks": []}

    monkeypatch.setattr(bd.Bd, "run", run)
    monkeypatch.setattr(cli.phase, "_raw", lambda _: {"root": root["id"], "plugin": {}, "plan": "plan.jsonl"})
    monkeypatch.setattr(plan_graph, "read_index", lambda *_: ([], []))
    monkeypatch.setattr(cli.atm, "validate_phase_lead", lambda *_: None)
    monkeypatch.setattr(cli.atm, "_members", lambda *_: [{"name": "qa"}])
    monkeypatch.setattr(cli, "_config", lambda *_: (config, tmp_path))
    monkeypatch.setattr(cli, "_load_profile", lambda *_: loaded)
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: subprocess.CompletedProcess(args, 0, "", ""))
    cli.verify("p", cwd=tmp_path)
    assert sum("--readonly" in args for args in calls) == 2
    assert sum(args[:2] == ["list", "--id"] for args in calls) == 0
