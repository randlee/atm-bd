"""Compare the runtime bead models to schemas generated from the Rust types."""

from copy import deepcopy

import pytest
from atm_bd.models import beads
from atm_bd_types._native import bead_schemas

GROUPS = ("Bead", "Branch", "Work", "Sprint", "Review", "Finding", "Root", "Stack", "Layer", "Metadata", "Dependency")


def shape(schema, definitions):
    if "$ref" in schema:
        name = schema["$ref"].rsplit("/", 1)[-1]
        return shape(definitions[name], definitions) if "enum" in definitions[name] else {"ref": name}
    if "anyOf" in schema:
        return {"union": sorted((shape(item, definitions) for item in schema["anyOf"]), key=repr)}
    kind = schema.get("type")
    if isinstance(kind, list):
        return {
            "union": sorted(
                (shape({**schema, "type": item} if item != "null" else {"type": "null"}, definitions) for item in kind),
                key=repr,
            )
        }
    result = {key: schema[key] for key in ("type", "enum", "minimum") if key in schema}
    if "items" in schema:
        result["items"] = shape(schema["items"], definitions)
    return result


def differences(group, rust, python, aliases):
    result = []
    rp, pp = rust.get("properties", {}), python.get("properties", {})
    alias_fields = {alias for name, choices in aliases.items() for alias in choices if alias != name}
    for name, choices in aliases.items():
        for alias in choices:
            if alias not in rp or shape(rp[alias], rust.get("definitions", {})) != shape(
                rp.get(name, {}), rust.get("definitions", {})
            ):
                result.append(f"{group}.{name}: alias {alias} schema differs")
    rp = {name: value for name, value in rp.items() if name not in alias_fields}
    for field in sorted(rp.keys() | pp.keys()):
        if field not in rp or field not in pp:
            result.append(f"{group}.{field}: field missing")
        elif shape(rp[field], rust.get("definitions", {})) != shape(pp[field], python.get("$defs", {})):
            result.append(f"{group}.{field}: type or value set differs")
        elif rp[field].get("x-validation-aliases", [field]) != aliases.get(field, [field]):
            result.append(f"{group}.{field}: aliases differ")
    for field in sorted(set(rust.get("required", [])) ^ set(python.get("required", []))):
        result.append(f"{group}.{field}: required set differs")
    if rust.get("additionalProperties") != python.get("additionalProperties"):
        result.append(f"{group}: unknown-key behavior differs")
    return result


def model_schema(name):
    model = getattr(beads, name)
    aliases = {
        field: list(info.validation_alias.choices)
        for field, info in model.model_fields.items()
        if hasattr(info.validation_alias, "choices")
    }
    return model.model_json_schema(), aliases


@pytest.mark.parametrize("name", GROUPS)
def test_pydantic_agrees_with_rust_schema(name):
    schema, aliases = model_schema(name)
    assert differences(name, bead_schemas()[name], schema, aliases) == []


@pytest.mark.parametrize("drift,field", [("rename", "branch"), ("values", "difficulty"), ("required", "line_budget")])
def test_drift_reports_group_and_field(drift, field):
    name = "Branch" if drift == "rename" else "Work"
    python, aliases = model_schema(name)
    changed = deepcopy(python)
    if drift == "rename":
        changed["properties"]["renamed"] = changed["properties"].pop(field)
    elif drift == "values":
        changed["properties"][field]["anyOf"][0]["enum"].append("other")
    else:
        changed["required"] = [field]
    assert any(f"{name}.{field}" in issue for issue in differences(name, bead_schemas()[name], changed, aliases))
