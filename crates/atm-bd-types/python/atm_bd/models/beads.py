from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Annotated

from pydantic import AfterValidator, AliasChoices, BaseModel, ConfigDict, Field, StrictInt, ValidationError

# the description holds a numbered '## Deliverables' list starting at 1
DELIVERABLES = r"(?m)^## Deliverables[^\n]*\n(?:[^\n#][^\n]*\n|\n)*[ \t]*1[.)][ \t]+\S"
NonEmpty = Annotated[str, Field(min_length=1)]


def ids_or_none(v: list[str]) -> list[str]:
    if not v:
        raise ValueError('list the ids, or exactly ["NONE"]')
    if "NONE" in v and len(v) > 1:
        raise ValueError("mixes NONE with ids")
    return v


IdList = Annotated[list[NonEmpty], AfterValidator(ids_or_none)]


class Dependency(BaseModel):
    model_config = ConfigDict(extra="allow")
    type: str = Field(validation_alias=AliasChoices("type", "dependency_type"))
    depends_on_id: str = Field(validation_alias=AliasChoices("depends_on_id", "id"))


class Bead(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: NonEmpty
    dependencies: list[Dependency] = []

    def blocks(self) -> list[str]:
        return [d.depends_on_id for d in self.dependencies if d.type == "blocks"]


class SharedMetadata(BaseModel):
    model_config = ConfigDict(extra="allow")
    phase: NonEmpty | None = None


class SharedBead(Bead):
    title: NonEmpty
    labels: list[str]
    status: NonEmpty
    metadata: SharedMetadata = Field(default_factory=SharedMetadata)


class DevMetadata(SharedMetadata):
    line_budget: StrictInt = Field(frozen=True)


FixMetadata = DevMetadata


class DevBead(SharedBead):
    metadata: DevMetadata  # pyright: ignore[reportIncompatibleVariableOverride, reportGeneralTypeIssues]


FixBead = DevBead


MODELS_BY_STAGE: dict[str, type[Bead]] = {"stage:dev": DevBead, "stage:fix": FixBead}
MODELS = {
    f"{kind}-bead": MODELS_BY_STAGE.get(f"stage:{kind}", SharedBead)
    for kind in ("sprint", "dev", "qa", "fix", "finding", "stack", "root", "gate")
}


def problems(bead: dict, model: type[Bead]) -> list[str]:
    try:
        model.model_validate(bead)
    except ValidationError as exc:
        out: list[str] = []
        for e in exc.errors():
            where = ".".join(str(p) for p in e["loc"])
            msg = e["msg"].removeprefix("Value error, ")
            out.append(f"{bead.get('id', '?')}: {where + ': ' if where else ''}{msg}")
        return out
    return []


def validate_phase(
    beads: list[dict], root: str | None = None, models: dict[str, type[Bead]] | None = None
) -> list[str]:
    found = []
    if root is None:
        root = next((str(b["id"]) for b in beads if re.fullmatch(r".+-phase-[a-z0-9]+", str(b.get("id", "")))), "")
    rows = [
        b for b in beads if not root or b.get("id") == root or str(b.get("id", "")).startswith((root + ".", root + "-"))
    ]
    expected_phase = root.split("-phase-", 1)[1] if "-phase-" in root else None
    for bead in rows:
        if "anchor" in (bead.get("labels") or []) or bead.get("status") == "closed":
            continue
        metadata = bead.get("metadata") or {}
        if "phase" in metadata and expected_phase and metadata["phase"] != expected_phase:
            found.append(f"{bead['id']}: metadata.phase must match phase {expected_phase}")
        stages = [label for label in bead.get("labels", []) if label.startswith("stage:")]
        stage = "stage:root" if bead.get("id") == root else stages[0] if len(stages) == 1 else ""
        found.extend(problems(bead, MODELS_BY_STAGE.get(stage, SharedBead)))
        model = (models or {}).get(stage)
        if model:
            found.extend(problems(bead, model))
        if "stage:sprint" in stages and "line_budget" in bead.get("metadata", {}):
            try:
                budget = DevMetadata.model_validate(bead["metadata"]).line_budget
                children = [b for b in rows if b.get("parent") == bead["id"] and "stage:dev" in b.get("labels", [])]
                if budget != sum(DevMetadata.model_validate(b["metadata"]).line_budget for b in children):
                    found.append(f"{bead['id']}: line_budget must equal the sum of its children's line_budget")
            except ValidationError:
                found.append(f"{bead['id']}: cannot check line_budget sum until the budgets validate")
    return found


def export_schemas(directory: Path) -> None:
    for name, model in MODELS.items():
        (directory / f"{name}.schema.json").write_text(json.dumps(model.model_json_schema(), indent=2) + "\n")
