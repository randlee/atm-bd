from __future__ import annotations

import json

import pytest
from atm_bd import relations
from atm_bd.relations import ComposeRefusal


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
