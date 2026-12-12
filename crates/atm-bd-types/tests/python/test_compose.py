"""Real preview calls and deterministic injected sc-compose failures."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from atm_bd import ComposeRefusal, compose, relations


def request():
    return {
        "template": "sample.formula.toml.j2",
        "formula_name": "sample",
        "compose_variables": {},
        "bead_variables": {},
        "parent": "proj-1",
        "ref": "chain",
        "relations": [],
    }


def runner_with(result):
    calls = []

    def runner(args, cwd, timeout):
        calls.append((args, cwd, timeout))
        if args == ["sc-compose", "--version"]:
            return 0, "sc-compose 1.9.0\n", ""
        if isinstance(result, Exception):
            raise result
        return result

    return runner, calls


def test_repour_passes_authorization_saves_receipt_and_returns_graph(tmp_path):
    graph = {"ids": {"work": "proj-1.chain.work"}, "nodes": [{"id": "work"}], "edges": []}
    receipt = json.dumps({"payload": {"outcome": "succeeded", "graph": graph}})
    runner, calls = runner_with((0, receipt, ""))
    assert compose("repour", request(), tmp_path, runner=runner) == graph
    args, cwd, timeout = calls[1]
    assert args[:3] == ["sc-compose", "bead", "repour"] and cwd == tmp_path.resolve() and timeout == 120
    path = Path(args[4])
    saved = json.loads(path.read_text())
    assert saved["operation"] == "repour" and saved["schema"] == "sc-compose/beads/v1"
    assert saved["working_directory"] == str(tmp_path.resolve())
    assert saved["pour_authorization"] == "CreatePersistentBeads"
    assert path.with_name(path.name.replace(".request.json", ".repour.receipt.json")).read_text() == receipt
    assert (path.parent / ".gitignore").read_text() == "*\n"


def test_preview_removes_authorization(tmp_path):
    graph = {"ids": {}, "nodes": [], "edges": []}
    runner, calls = runner_with((0, json.dumps({"payload": {"outcome": "succeeded", "graph": graph}}), ""))
    data = {**request(), "pour_authorization": "CreatePersistentBeads"}
    assert compose("attach", data, tmp_path, preview=True, runner=runner) == graph
    assert calls[1][0][2] == "preview-attach"
    document = json.loads(Path(calls[1][0][4]).read_text())
    assert document["operation"] == "preview_attach" and "pour_authorization" not in document
    assert data["pour_authorization"] == "CreatePersistentBeads"


def test_template_outside_repo_refuses_before_writes(tmp_path):
    with pytest.raises(ComposeRefusal) as caught:
        compose("pour", {**request(), "template": "../outside"}, tmp_path)
    assert caught.value.code == "COMPOSE_TEMPLATE_OUTSIDE_REPO"
    assert str(caught.value) == (
        f"COMPOSE_TEMPLATE_OUTSIDE_REPO: Template ../outside is outside {tmp_path.resolve()}. "
        "Choose a repo-relative template and retry."
    )
    assert not (tmp_path / ".atm-bd").exists()


def test_timeout_has_exact_remedy(tmp_path):
    runner, _ = runner_with(subprocess.TimeoutExpired("sc-compose", 120))
    with pytest.raises(ComposeRefusal) as caught:
        compose("attach", request(), tmp_path, runner=runner)
    path = tmp_path.resolve() / ".atm-bd/pour/proj-1.chain.sample.request.json"
    assert caught.value.code == "COMPOSE_TIMEOUT"
    assert str(caught.value) == (
        f"COMPOSE_TIMEOUT: sc-compose timed out after 120 seconds; request {path}. Inspect partial beads before retrying."
    )


def test_unusable_receipt_preserves_exit_stderr_and_request(tmp_path):
    runner, _ = runner_with((2, "bad json", "broken"))
    with pytest.raises(ComposeRefusal) as caught:
        compose("pour", request(), tmp_path, runner=runner)
    path = tmp_path.resolve() / ".atm-bd/pour/proj-1.chain.sample.request.json"
    assert (
        str(caught.value)
        == f"COMPOSE_FAILED: No usable receipt (exit 2): broken; request {path}. Inspect the request and retry."
    )


@pytest.mark.parametrize(
    "payload,diagnostics,code,detail",
    [
        (
            {"outcome": "failed", "error": {"code": "BEADS_CUSTOM", "message": "bad formula"}},
            [],
            "BEADS_CUSTOM",
            "bad formula",
        ),
        ({"outcome": {"refused": {"code": "BEADS_REFUSED"}}}, [], "BEADS_REFUSED", "sc-compose did not succeed"),
        ({"outcome": "failed"}, [{"code": "BEADS_DIAGNOSTIC", "message": "bad data"}], "BEADS_DIAGNOSTIC", "bad data"),
    ],
)
def test_sc_compose_code_is_passed_through(tmp_path, payload, diagnostics, code, detail):
    runner, _ = runner_with((2, json.dumps({"payload": payload, "diagnostics": diagnostics}), ""))
    with pytest.raises(ComposeRefusal) as caught:
        compose("attach", request(), tmp_path, runner=runner)
    path = tmp_path.resolve() / ".atm-bd/pour/proj-1.chain.sample.request.json"
    assert caught.value.code == code
    assert (
        str(caught.value)
        == f"{code}: sc-compose failed (exit 2): {detail}; request {path}. Inspect the request and retry."
    )


@pytest.mark.parametrize("version", ["sc-compose 1.8.9", "bad version"])
def test_old_or_invalid_sc_compose_refuses_before_writes(tmp_path, version):
    with pytest.raises(ComposeRefusal) as caught:
        compose("pour", request(), tmp_path, runner=lambda args, cwd, timeout: (0, version, ""))
    assert str(caught.value) == (
        "COMPOSE_FAILED: sc-compose 1.9.0 or newer is required. Install sc-compose 1.9.0 or newer and retry."
    )
    assert not (tmp_path / ".atm-bd").exists()


def test_relation_each_expansion_and_deduplication(tmp_path):
    sidecar = tmp_path / "relations.json"
    sidecar.write_text(
        json.dumps(
            {
                "options": {
                    "B": {
                        "relations": [
                            {
                                "each": "predecessors",
                                "from": "step:{vars[step]}",
                                "to": "bead:{each}",
                                "type": "blocks",
                            },
                        ]
                    }
                },
                "relations": [{"from": "step:{vars[step]}", "to": "bead:{vars[parent]}", "type": "parent-child"}],
            }
        )
    )
    result = relations(sidecar, {"option": "B", "step": "build", "parent": "proj-1", "predecessors": ["a", "a", "b"]})
    assert result == [
        {"from": "step:build", "to": "bead:a", "type": "blocks"},
        {"from": "step:build", "to": "bead:b", "type": "blocks"},
        {"from": "step:build", "to": "bead:proj-1", "type": "parent-child"},
    ]


@pytest.mark.skipif(shutil.which("sc-compose") is None, reason="sc-compose 1.9.0 is not installed")
@pytest.mark.parametrize("op", ["pour", "attach"])
def test_real_sc_compose_preview_with_controlled_bd(tmp_path, op):
    (tmp_path / ".beads").mkdir()
    (tmp_path / "sample.formula.toml.j2").write_text('formula = "sample"\nversion = 1\ntype = "workflow"\n')
    fake = tmp_path / "bd-fake"
    fake.write_text("""#!/bin/sh
case "$1" in
  cook) printf '%s\\n' '{"formula":"sample","type":"workflow","steps":[{"id":"work","title":"Work"}]}' ;;
  show) printf '%s\\n' '[{"id":"proj-1"}]' ;;
  where) printf '{"path":"%s/.beads"}\\n' "$PWD" ;;
  create) printf '%s\\n' '{}' ;;
  *) printf '%s\\n' '{}' ;;
esac
""")
    fake.chmod(0o755)
    data = {**request(), "bd_executable": str(fake)}
    if op == "pour":
        data.pop("parent")
        data.pop("ref")
    graph = compose(op, data, tmp_path, preview=True)
    assert isinstance(graph["ids"], dict) and isinstance(graph["nodes"], list) and isinstance(graph["edges"], list)
    assert graph["nodes"]


def test_new_error_ids_are_available_on_both_surfaces():
    from atm_bd_types import ErrorId

    assert ErrorId.COMPOSE_FAILED.name == "COMPOSE_FAILED"
    assert ErrorId.COMPOSE_TIMEOUT.name == "COMPOSE_TIMEOUT"
    assert ErrorId.COMPOSE_TEMPLATE_OUTSIDE_REPO.name == "COMPOSE_TEMPLATE_OUTSIDE_REPO"
    assert ErrorId.FINDINGS_IDS_INVALID.name == "FINDINGS_IDS_INVALID"


def test_symlinked_template_outside_repo_is_refused(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    outside = tmp_path / "outside"
    outside.write_text("formula = 'x'")
    (repo / "link").symlink_to(outside)
    with pytest.raises(ComposeRefusal) as caught:
        compose("pour", {**request(), "template": "link"}, repo)
    assert caught.value.code == "COMPOSE_TEMPLATE_OUTSIDE_REPO"
    assert not (repo / ".atm-bd").exists()


def test_missing_sc_compose_gets_exact_install_remedy(tmp_path):
    def missing(args, cwd, timeout):
        raise FileNotFoundError("sc-compose")

    with pytest.raises(ComposeRefusal) as caught:
        compose("pour", request(), tmp_path, runner=missing)
    assert str(caught.value) == (
        "COMPOSE_FAILED: sc-compose 1.9.0 or newer is required. Install sc-compose 1.9.0 or newer and retry."
    )


def test_invalid_relation_each_list_is_rejected(tmp_path):
    sidecar = tmp_path / "relations.json"
    sidecar.write_text(
        json.dumps({"relations": [{"each": "peers", "from": "step:x", "to": "bead:{each}", "type": "blocks"}]})
    )
    with pytest.raises(ComposeRefusal) as caught:
        relations(sidecar, {"peers": [None]})
    assert (
        str(caught.value)
        == "COMPOSE_FAILED: Relation variable peers must be a list of strings. Fix the sidecar variables and retry."
    )


def option_sidecar(path, *, default=True):
    data = {
        "options": {
            "A": {"relations": [{"from": "step:a", "to": "step:b", "type": "blocks"}]},
            "B": {"relations": [{"from": "step:b", "to": "step:c", "type": "blocks"}]},
        },
        "relations": [{"from": "step:c", "to": "bead:root", "type": "parent-child"}],
    }
    if default:
        data["default_option"] = "A"
    path.write_text(json.dumps(data))


def test_relations_default_option_and_explicit_option(tmp_path):
    sidecar = tmp_path / "relations.json"
    option_sidecar(sidecar)
    default = relations(sidecar, {})
    explicit = relations(sidecar, {"option": "B"})
    assert default[0] == {"from": "step:a", "to": "step:b", "type": "blocks"}
    assert explicit[0] == {"from": "step:b", "to": "step:c", "type": "blocks"}
    assert default[1] == explicit[1] == {"from": "step:c", "to": "bead:root", "type": "parent-child"}


@pytest.mark.parametrize("selection", ["Z", None])
def test_relations_unknown_or_missing_option_refuses_with_valid_options(tmp_path, selection):
    sidecar = tmp_path / "relations.json"
    option_sidecar(sidecar, default=False)
    values = {} if selection is None else {"option": selection}
    with pytest.raises(ComposeRefusal) as caught:
        relations(sidecar, values)
    assert caught.value.code == "COMPOSE_FAILED"
    assert str(caught.value) == (
        f"COMPOSE_FAILED: Sidecar {sidecar}: option {selection!r} is invalid; valid options: A, B. "
        "pass vars option=<one of A, B>"
    )


def test_missing_sidecar_is_typed_and_actionable(tmp_path):
    sidecar = tmp_path / "missing.json"
    with pytest.raises(ComposeRefusal) as caught:
        relations(sidecar, {})
    assert caught.value.code == "COMPOSE_FAILED"
    assert str(caught.value) == f"COMPOSE_FAILED: Sidecar {sidecar}: file not found. Restore the sidecar and retry."


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        ('{"oops":', "invalid JSON at line 1, column 9"),
        ("[]", "expected a JSON object"),
        ('{"options":[]}', "options must be an object"),
        ('{"relations":[{}]}', "every relation needs string from, to, and type"),
    ],
)
def test_malformed_sidecar_is_typed_and_actionable(tmp_path, content, reason):
    sidecar = tmp_path / "bad.json"
    sidecar.write_text(content)
    with pytest.raises(ComposeRefusal) as caught:
        relations(sidecar, {})
    assert caught.value.code == "COMPOSE_FAILED"
    assert str(caught.value) == f"COMPOSE_FAILED: Sidecar {sidecar}: {reason}. Fix the sidecar and retry."
