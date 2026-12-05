from __future__ import annotations

import json
import subprocess

import atm_bd
import pytest
from atm_bd import stack_api
from atm_bd_types import ErrorId


def _ledger_runner(metadata: dict, monkeypatch):
    writes: list[tuple[list[str], str | None]] = []

    def run(args: list[str], **kwargs):
        if args[:2] == ["bd", "show"]:
            stdout = json.dumps([{"metadata": metadata}])
        elif args[:2] == ["bd", "update"]:
            writes.append((args, kwargs.get("env", {}).get("BEADS_ACTOR")))
            metadata.clear()
            metadata.update(json.loads(args[args.index("--metadata") + 1]))
            stdout = ""
        else:
            raise AssertionError(f"unexpected command: {args!r}")
        return subprocess.CompletedProcess(args, 0, stdout, "")

    monkeypatch.setattr(stack_api, "run_command", run)
    return writes


def test_append_layer_uses_trunk_for_empty_ledger_and_is_public(monkeypatch, tmp_path) -> None:
    metadata = {"trunk": "main", "layers": []}
    writes = _ledger_runner(metadata, monkeypatch)
    monkeypatch.setenv("ATM_IDENTITY", "dev@team")
    monkeypatch.setenv("BEADS_ACTOR", "stale-host")

    result = atm_bd.append_layer("stack-1", "feature/one", "a" * 40, 31, repo=tmp_path)

    assert (result.branch, result.head, result.pr, result.base) == (
        "feature/one",
        "a" * 40,
        31,
        "main",
    )
    assert metadata["layers"] == [{"branch": "feature/one", "head": "a" * 40, "pr": 31, "base": "main"}]
    assert writes[0][1] == "dev@team"


def test_append_layer_uses_previous_branch_as_base(monkeypatch, tmp_path) -> None:
    metadata = {
        "trunk": "main",
        "layers": [{"branch": "feature/one", "head": "a" * 40, "pr": 31, "base": "main"}],
    }
    _ledger_runner(metadata, monkeypatch)

    result = atm_bd.append_layer("stack-1", "feature/two", "b" * 40, 32, repo=tmp_path)

    assert result.base == "feature/one"
    assert metadata["layers"][-1] == {
        "branch": "feature/two",
        "head": "b" * 40,
        "pr": 32,
        "base": "feature/one",
    }


def test_append_layer_refuses_duplicate_branch_with_remedy(monkeypatch, tmp_path) -> None:
    metadata = {
        "trunk": "main",
        "layers": [{"branch": "feature/one", "head": "a" * 40, "pr": 31, "base": "main"}],
    }
    writes = _ledger_runner(metadata, monkeypatch)

    with pytest.raises(atm_bd.StackAppendError) as caught:
        atm_bd.append_layer("stack-1", "feature/one", "b" * 40, 32, repo=tmp_path)

    assert caught.value.refusal.id == ErrorId.STACK_NOT_RECORDED
    assert "Choose a new branch" in str(caught.value)
    assert writes == []


def test_append_layer_refuses_missing_stack_bead_with_remedy(monkeypatch, tmp_path) -> None:
    def missing(args: list[str], **_kwargs):
        return subprocess.CompletedProcess(args, 1, "", "no issue found matching stack-1")

    monkeypatch.setattr(stack_api, "run_command", missing)

    with pytest.raises(atm_bd.StackAppendError) as caught:
        atm_bd.append_layer("stack-1", "feature/one", "a" * 40, 31, repo=tmp_path)

    assert caught.value.refusal.id == ErrorId.BEAD_NOT_FOUND
    assert "Create or correct the stack bead" in str(caught.value)


def test_append_layer_refuses_missing_trunk_with_remedy(monkeypatch, tmp_path) -> None:
    _ledger_runner({"layers": []}, monkeypatch)

    with pytest.raises(atm_bd.StackAppendError) as caught:
        atm_bd.append_layer("stack-1", "feature/one", "a" * 40, 31, repo=tmp_path)

    assert caught.value.refusal.id == ErrorId.PHASE_CONFIG_INVALID
    assert "Set metadata.trunk on the stack bead" in str(caught.value)
