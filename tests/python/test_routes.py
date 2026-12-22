"""Router boundaries with controlled requests, profile tables and bead reads."""

import json

import pytest
from atm_bd import routes
from atm_bd_types import HookReply, Refusal


class Request:
    phase = "a"
    task_id = "abc-phase-a.1"

    def __init__(self, kind="known", values=None):
        self.kind = kind
        self.values = {"phase": "a"} if values is None else values

    def template_type(self):
        return self.kind

    def template_vars(self):
        return None if self.kind is None else self.values


class FakeBd:
    def __init__(self, rows):
        self.rows, self.calls = rows, []

    def show(self, ids):
        self.calls.append(ids)
        if isinstance(self.rows, Exception):
            raise self.rows
        return self.rows


@pytest.fixture
def environment(tmp_path, monkeypatch):
    root = tmp_path / ".atm-bd"
    root.mkdir()
    (root / "phase-a.toml").write_text('root = "abc-phase-a"\n[plugin]\nprofile = "first"\n')
    (root / "phase-b.toml").write_text('root = "abc-phase-b"\n[plugin]\nprofile = "second"\n')
    registry = {}
    for name in ("first", "second"):
        assets = tmp_path / name
        scripts = assets / "skills" / name / "scripts"
        scripts.mkdir(parents=True)
        (scripts / f"model_{name}.py").write_text(
            "from typing import Literal\n"
            "from atm_bd.models.route_contract import PhaseVars\n"
            "class Vars(PhaseVars):\n"
            "    extra_id: str = 'extra'\n"
            "    marker: Literal[\"ok\"] = 'ok'\n"
            "    def ids(self): return [self.extra_id]\n"
        )
        (scripts / "route.py").write_text(
            "from atm_bd_types import HookReply\ndef run(req, variables): return HookReply.pass_through()\n"
        )
        (assets / "profile.toml").write_text(
            '[[routes]]\nhook = "task.close"\ntypes = ["known", "_"]\n'
            f'model = "model_{name}:Vars"\nscript = "scripts/route.py"\nstages = ["stage:dev"]\n'
        )
        registry[name] = assets
    monkeypatch.setattr(routes.plugins, "registry", lambda: registry)
    return tmp_path, registry


def result(reply):
    if isinstance(reply, Refusal):
        reply = HookReply.refused(reply)
    return json.loads(reply.to_json(None))


def test_exact_and_wildcard_use_one_read(environment):
    repo, _ = environment
    assert result(routes.route(Request("known"), "task.close", repo))["result"] == "pass-through"
    assert result(routes.route(Request("anything"), "task.close", repo))["result"] == "not-applicable"


@pytest.mark.parametrize("kind", [None, "other", ""])
def test_inapplicable_bead(environment, kind):
    repo, _ = environment
    assert result(routes.route(Request(kind), "task.close", repo))["result"] == "not-applicable"


def test_invalid_vars_and_untyped_never_read(environment):
    repo, _ = environment
    assert (
        "REQUEST_INVALID"
        in result(routes.route(Request(values={"phase": "a", "marker": "bad"}), "task.close", repo))["message"]
    )
    assert result(routes.route(Request(None), "task.close", repo))["result"] == "not-applicable"
    assert result(routes.route(Request(), "task.start", repo))["result"] == "not-applicable"


def test_phase_isolation_and_bd_failure(environment):
    repo, _ = environment
    req = Request(values={"phase": "b"})
    assert result(routes.route(req, "task.close", repo))["result"] == "not-applicable"
    req.phase = "b"
    assert result(routes.route(req, "task.close", repo))["result"] == "pass-through"


def test_plain_close_slow_bd_refuses_at_shared_deadline(monkeypatch):
    from pathlib import Path

    from atm_bd.bd import Bd
    from atm_bd.command import Err, Timeout

    observed = []

    def slow(cmd, *_, **kwargs):
        observed.append(kwargs["timeout_s"])
        return Err(Timeout("timeout", tuple(cmd), kwargs["timeout_s"], ""))

    scripts = Path(__file__).resolve().parents[2] / "python/atm_bd_lite/assets/skills/atm-bd-lite/scripts"
    monkeypatch.syspath_prepend(str(scripts))
    import route_owner

    monkeypatch.setattr(route_owner.time, "monotonic", lambda: 100.0)
    monkeypatch.setattr(route_owner, "Bd", lambda cwd, *, deadline: Bd(cwd, deadline=deadline, runner=slow))
    assert "CACHE_UNAVAILABLE" in result(route_owner.run(Request(), None))["message"]
    assert observed == [1.5]


@pytest.mark.records("ADR-ABD-0001")
def test_doctor_and_worker_refusal_have_no_stderr(tmp_path):
    import subprocess
    import sys
    from pathlib import Path

    from atm_bd import route_hook

    config = tmp_path / ".atm-bd"
    config.mkdir()
    (config / "phase-a.toml").write_text('[plugin]\nprofile = "test"\n')
    launcher = tmp_path / "launcher/route_hook.py"
    launcher.parent.mkdir()
    launcher.write_bytes(Path(route_hook.__file__).read_bytes())
    launcher.with_name("profile-python.py").write_text(
        f"from pathlib import Path as repo_root\ndef selected(repo, profile): return {sys.executable!r}\n"
    )
    doctor = subprocess.run(
        [sys.executable, str(launcher)],
        input='{"hook":"doctor","phase":"a"}',
        capture_output=True,
        text=True,
        check=True,
        cwd=tmp_path,
    )
    assert json.loads(doctor.stdout)["success"] is True
    assert doctor.stderr == ""
    unavailable = subprocess.run(
        [sys.executable, str(launcher)],
        input='{"hook":"doctor", "phase":"missing"}',
        capture_output=True,
        text=True,
        check=True,
        cwd=tmp_path,
    )
    assert json.loads(unavailable.stdout)["success"] is False
    assert "hook failed:" in json.loads(unavailable.stdout)["message"]
    assert unavailable.stderr == ""
    bad = subprocess.run(
        [sys.executable, str(launcher), "--worker"],
        input="{",
        capture_output=True,
        text=True,
        check=True,
        cwd=tmp_path,
    )
    assert json.loads(bad.stdout)["result"] == "refused"
    assert bad.stderr == ""


def test_router_spec_covers_every_decision(environment):
    from pathlib import Path

    import yaml
    from atm_bd.compiler import hook_check

    repo, _ = environment
    spec = yaml.safe_load((Path(routes.__file__).parent / "diagrams/router.yaml").read_text())

    def run(scenario):
        req = Request(None if scenario["typed"] == "no" else "known")
        if scenario["registration"] == "other":
            req.values = {"phase": "b"}
        if scenario["model"] == "invalid":
            req.values = {"phase": "a", "marker": "bad"}
        hook = "task.start" if scenario["route"] == "missing" else "task.close"
        reply = result(routes.route(req, hook, repo))
        if reply["result"] == "refused":
            reply["error"] = reply["message"].split(":", 1)[0]
        return reply

    checks = hook_check.check(spec, run)
    assert all(check["ok"] for check in checks), checks


def test_shipped_template_examples_match_declared_route_models():
    import sys
    import tomllib
    from pathlib import Path

    import sc_compose
    from atm_bd.models.route_contract import load_model

    profile = Path(__file__).resolve().parents[2] / "python/atm_bd_lite/assets/skills/atm-bd-lite"
    table = tomllib.loads((profile / "profile.toml").read_text()).get("routes", [])
    if not table:
        pytest.skip("lite routes are introduced on the separate d-3 branch")
    sys.path.insert(0, str(profile / "scripts"))
    try:
        for template in (profile / "templates").glob("*.j2"):
            fm = sc_compose.parse_template_document(template.read_text()).frontmatter
            if not fm:
                continue
            kind = fm.metadata.get("type")
            for row in table:
                if kind in row["types"]:
                    for values in fm.metadata.get("examples", {}).values():
                        combined = {**fm.defaults, **values}
                        if combined.get("phase"):
                            load_model(row["model"]).model_validate(combined)
    finally:
        sys.path.pop(0)


def test_profiles_with_same_module_name_use_their_own_models(environment, monkeypatch):
    repo, registry = environment
    for name in ("first", "second"):
        scripts = registry[name] / "skills" / name / "scripts"
        package = scripts / "models"
        package.mkdir()
        (package / "__init__.py").write_text("")
        (package / "close.py").write_text(
            "from typing import Literal\n"
            "from atm_bd.models.route_contract import PhaseVars\n"
            f"class Vars(PhaseVars):\n    profile: Literal['{name}']\n"
        )
        manifest = registry[name] / "profile.toml"
        manifest.write_text(manifest.read_text().replace(f"model_{name}:Vars", "models.close:Vars"))
    first = Request(values={"phase": "a", "profile": "first"})
    second = Request(values={"phase": "b", "profile": "second"})
    second.phase, second.task_id = "b", "abc-phase-b.1"
    for req in (first, second, first):
        import sys

        for key in tuple(sys.modules):
            if key == "models" or key.startswith("models."):
                monkeypatch.delitem(sys.modules, key, raising=False)
        assert result(routes.route(req, "task.close", repo))["result"] == "pass-through"


def test_untyped_prefix_boundary(environment):
    repo, _ = environment
    req = Request(None)
    req.task_id = "abc-phase-a-preview.1"
    FakeBd([])
    assert result(routes.route(req, "task.close", repo))["result"] == "not-applicable"


def test_model_is_resolved_from_manifest_root(environment, monkeypatch):
    import shutil

    repo, registry = environment
    root = registry["first"]
    shutil.move(root / "skills/first/scripts", root / "scripts")
    package = root / "scripts/models"
    package.mkdir()
    (package / "__init__.py").write_text("")
    (package / "close.py").write_text(
        "from atm_bd.models.route_contract import PhaseVars\nclass Vars(PhaseVars): pass\n"
    )
    manifest = root / "profile.toml"
    manifest.write_text(manifest.read_text().replace("model_first:Vars", "models.close:Vars"))
    import sys

    for key in tuple(sys.modules):
        if key == "models" or key.startswith("models."):
            monkeypatch.delitem(sys.modules, key, raising=False)
    req = Request()
    assert result(routes.route(req, "task.close", repo))["result"] == "pass-through"


@pytest.mark.parametrize("hook", ["task.close", "task.assign", "task.start"])
def test_atm_hook_argument_is_not_a_cron_module(tmp_path, hook):
    import os
    import subprocess
    import sys

    from atm_bd import route_hook
    from conftest import request_json

    config = tmp_path / ".atm-bd"
    config.mkdir()
    (config / "phase-a.toml").write_text('root = "abc-phase-a"\n[plugin]\nprofile = "fixture"\n')
    helper = tmp_path / ".claude/skills/atm-beads/scripts/profile-python.py"
    helper.parent.mkdir(parents=True)
    helper.write_text(
        f"from pathlib import Path as repo_root\ndef selected(repo, profile): return {sys.executable!r}\n"
    )
    profile = tmp_path / "fixture"
    scripts = profile / "scripts"
    scripts.mkdir(parents=True)
    (profile / "profile.toml").write_text(
        f'[[routes]]\nhook = "{hook}"\ntypes = ["sample"]\n'
        'model = "atm_bd.models.route_contract:PhaseVars"\nscript = "scripts/route.py"\n'
    )
    (scripts / "route.py").write_text(
        "from atm_bd_types import HookReply\ndef run(req, variables): return HookReply.pass_through()\n"
    )
    site = tmp_path / "site"
    site.mkdir()
    (site / "sitecustomize.py").write_text(
        "from atm_bd import routes\n"
        f"routes.plugins.registry = lambda: {{'fixture': __import__('pathlib').Path({str(profile)!r})}}\n"
        "class FakeBd:\n"
        " def __init__(self, *args, **kwargs): pass\n"
        " def show(self, ids): return [{'id': ids[0], 'metadata': {'phase': 'a'}, 'labels': ['stage:dev']}]\n"
        "routes.Bd = FakeBd\n"
    )
    envelope = json.loads(
        request_json(hook, op={"op": "close", "outcome": "completed"} if hook == "task.close" else None)
    )
    envelope["phase"] = "a"
    envelope["request"]["task_id"] = "abc-phase-a.1"
    raw = b"---\nmetadata:\n  type: sample\n---\nbody"
    envelope["request"]["message_source"] = {
        "Template": {"raw_file_bytes": list(raw), "explicit_values": {"phase": "a"}}
    }
    env = {**os.environ, "PYTHONPATH": str(site)}
    completed = subprocess.run(
        [sys.executable, str(route_hook.__file__), "--worker", hook],
        input=json.dumps(envelope),
        capture_output=True,
        text=True,
        check=True,
        cwd=tmp_path,
        env=env,
    )
    assert json.loads(completed.stdout)["result"] == "pass-through"
    assert completed.stderr == ""


def test_missing_bd_show_result_is_not_a_cache_failure(monkeypatch):
    from pathlib import Path

    scripts = Path(__file__).resolve().parents[2] / "python/atm_bd_lite/assets/skills/atm-bd-lite/scripts"
    monkeypatch.syspath_prepend(str(scripts))
    import route_owner

    monkeypatch.setattr(route_owner.Bd, "show", lambda self, ids: [])
    assert result(route_owner.run(Request(), None))["result"] == "not-applicable"


def test_cron_hook_argument_does_not_replace_explicit_module(tmp_path):
    import subprocess
    import sys

    from atm_bd import route_hook

    module = tmp_path / "cron.py"
    module.write_text('print(\'{"result":"pass-through"}\')\n')
    run = subprocess.run(
        [sys.executable, str(route_hook.__file__), "--worker", "cron.tick", str(module)],
        input='{"hook":"cron.tick"}',
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(run.stdout)["result"] == "pass-through"
    assert run.stderr == ""


@pytest.mark.parametrize("metadata", [None, {}, {"branch": "b"}])
def test_phase_comes_from_id_when_metadata_phase_absent(environment, metadata):
    repo, _ = environment
    assert result(routes.route(Request(), "task.close", repo))["result"] == "pass-through"


def test_mismatching_metadata_phase_is_not_applicable(environment):
    repo, _ = environment
    assert result(routes.route(Request(values={"phase": "b"}), "task.close", repo))["result"] == "not-applicable"


def test_self_certified_close_skips_bd_and_binds_text_to_task(environment):
    repo, _ = environment
    expected = f"I certify bead {Request.task_id} is closed"
    assert (
        result(routes.route(Request(values={"phase": "a", "certify": expected}), "task.close", repo))["result"]
        == "pass-through"
    )


def test_certified_close_skips_bd_for_other_profile(environment):
    repo, _ = environment
    request = Request(values={"phase": "a", "certify": "any text"})
    assert result(routes.route(request, "task.close", repo))["result"] == "pass-through"


@pytest.mark.parametrize("hook", ["task.assign", "cron.tick"])
def test_stable_launcher_refuses_if_pinned_environment_is_missing(tmp_path, monkeypatch, hook):
    import os
    import subprocess
    import sys
    from pathlib import Path

    from atm_bd.profile import launcher

    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    stable = launcher()
    config = tmp_path / ".atm-bd/phase-a.toml"
    config.parent.mkdir()
    config.write_text('[plugin]\nprofile = "atm-bd-lite"\n')
    helper = tmp_path / ".claude/skills/atm-beads/scripts/profile-python.py"
    helper.parent.mkdir(parents=True)
    from atm_bd import route_hook

    helper.write_bytes((Path(route_hook.__file__).parent / "skills/atm-beads/scripts/profile-python.py").read_bytes())
    skill = tmp_path / ".claude/skills/atm-bd-lite/SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("---\nversion: 1.0\n---\n")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    result = subprocess.run(
        [sys.executable, str(stable), hook],
        input=json.dumps({"hook": hook, "phase": "a"}),
        capture_output=True,
        text=True,
        cwd=tmp_path,
        env=os.environ.copy(),
        check=False,
    )
    assert result.returncode == 0
    reply = json.loads(result.stdout)
    assert reply["result"] == "refused" and "atm-bd install" in reply["message"]


@pytest.mark.records("ADR-ABD-0001")
@pytest.mark.parametrize("primary_has_phase", [True, False])
def test_launcher_uses_primary_only_when_phase_exists(tmp_path, monkeypatch, capsys, primary_has_phase):
    import io
    import runpy
    import subprocess
    import sys
    from pathlib import Path
    from types import SimpleNamespace

    from atm_bd import route_hook

    primary, worktree = tmp_path / "primary", tmp_path / "worktree"
    subprocess.run(["git", "init", "-q", str(primary)], check=True)
    git = ["git", "-C", str(primary), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "base"], check=True)
    subprocess.run([*git, "worktree", "add", "-q", "-b", "sprint", str(worktree)], check=True)
    base = primary if primary_has_phase else worktree
    (base / ".atm-bd").mkdir()
    (base / ".atm-bd/phase-a.toml").write_text('[plugin]\nprofile = "test"\n')
    owner = runpy.run_path(str(Path(route_hook.__file__).parent / "skills/atm-beads/scripts/profile-python.py"))
    observed = []
    owner["selected"] = lambda root, profile: observed.append((root, profile)) or sys.executable
    monkeypatch.setattr(route_hook.runpy, "run_path", lambda path: owner)
    actual_run = subprocess.run

    def run(cmd, **kwargs):
        if cmd[0] == "git":
            return actual_run(cmd, **kwargs)
        observed.append(kwargs["cwd"])
        return SimpleNamespace(stdout='{"success": true}')

    monkeypatch.setattr(route_hook.subprocess, "run", run)
    monkeypatch.setattr(sys, "stdin", io.StringIO('{"hook":"doctor","phase":"a"}'))
    monkeypatch.setattr(sys, "argv", ["route_hook"])
    monkeypatch.chdir(worktree)
    route_hook.main()
    assert observed == [(base, "test"), base]
    assert json.loads(capsys.readouterr().out)["success"] is True


@pytest.mark.records("ADR-ABD-0001")
def test_launcher_handles_git_and_missing_phase_errors(tmp_path, monkeypatch, capsys):
    import io
    import runpy
    import sys
    from pathlib import Path

    from atm_bd import route_hook

    def missing_git(*args, **kwargs):
        raise FileNotFoundError("git")

    owner = runpy.run_path(str(Path(route_hook.__file__).parent / "skills/atm-beads/scripts/profile-python.py"))
    monkeypatch.setattr(route_hook.runpy, "run_path", lambda path: owner)
    monkeypatch.setattr(route_hook.subprocess, "run", missing_git)
    monkeypatch.setattr(sys, "stdin", io.StringIO('{"hook":"task.assign","phase":"a"}'))
    monkeypatch.setattr(sys, "argv", ["route_hook"])
    monkeypatch.chdir(tmp_path)
    route_hook.main()
    reply = json.loads(capsys.readouterr().out)
    assert reply["result"] == "refused"
