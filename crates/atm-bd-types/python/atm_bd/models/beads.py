from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Annotated, Literal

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


class FamilyMetadata(BaseModel):
    model_config = ConfigDict(extra="allow")
    branch: NonEmpty
    worktree: NonEmpty
    pr_target: NonEmpty
    difficulty: Literal["hard", "normal", "fast", "medium", "easy"]


class SprintMetadata(FamilyMetadata):
    requirements: IdList
    adrs: IdList
    line_budget: StrictInt = Field(frozen=True)


class SprintBead(Bead):
    description: Annotated[str, Field(pattern=DELIVERABLES)]
    acceptance_criteria: NonEmpty
    metadata: SprintMetadata


class DevMetadata(FamilyMetadata):
    line_budget: StrictInt = Field(frozen=True)


class DevBead(Bead):
    metadata: DevMetadata


class FindingMetadata(BaseModel):
    model_config = ConfigDict(extra="allow")
    severity: Literal["blocking", "important", "minor"]
    reviewer: NonEmpty
    found_at_commit: NonEmpty


class FixMetadata(DevMetadata, FindingMetadata):
    finding_ref: NonEmpty


class FixBead(Bead):
    metadata: FixMetadata


class QaMetadata(FamilyMetadata):
    checked_bead: NonEmpty
    round: int = Field(ge=1)
    reviewers_round1: list[NonEmpty] = Field(min_length=1)


class QaBead(Bead):
    metadata: QaMetadata


class RootMetadata(BaseModel):
    model_config = ConfigDict(extra="allow")
    integration_branch: NonEmpty


class RootBead(Bead):
    metadata: RootMetadata


class FindingBead(Bead):
    metadata: FindingMetadata


MODELS_BY_STAGE: dict[str, type[Bead]] = {
    "stage:sprint": SprintBead,
    "stage:dev": DevBead,
    "stage:qa": QaBead,
    "stage:fix": FixBead,
    "stage:finding": FindingBead,
    "stage:root": RootBead,
    **dict.fromkeys(
        (
            "stage:" + name
            for name in "stack triage land audit gate plan plan-review review subtask plan-hardening plan-finding".split()  # noqa: SIM905
        ),
        Bead,
    ),
}
MODELS = {
    f"{kind}-bead": MODELS_BY_STAGE[f"stage:{kind}"]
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


def validate_phase(beads: list[dict], root: str | None = None) -> list[str]:
    if root:
        beads = [b for b in beads if b.get("id") == root or str(b.get("id", "")).startswith((root + ".", root + "-"))]
    found = []
    roots = {
        ident.split("-phase-", 1)[1]: ident
        for b in beads
        if re.fullmatch(r".+-phase-[a-z0-9]+", ident := str(b.get("id", "")))
    }
    for bead in beads:
        ident, labels = bead.get("id", "?"), bead.get("labels") or []
        if "anchor" in labels or bead.get("status") == "closed":
            continue
        phase = next((label[6:] for label in labels if isinstance(label, str) and label.startswith("phase-")), "")
        root = roots.get(phase)
        if root and not str(ident).startswith(root):
            found.append(f"{ident}: id must start with {root}; re-pour the bead under the phase root")
        stages = [label for label in labels if isinstance(label, str) and label.startswith("stage:")]
        model = MODELS_BY_STAGE.get(stages[0]) if len(stages) == 1 else None
        if ident in roots.values():
            model = RootBead
        elif bead.get("issue_type") == "gate":
            model = Bead
        found.extend(problems(bead, model) if model else [f"{ident}: no model"])
    for bead in beads:
        if bead.get("status") == "closed" or "stage:sprint" not in (bead.get("labels") or []):
            continue
        ident = bead.get("id", "?")
        children = [b for b in beads if b.get("parent") == ident and "stage:dev" in (b.get("labels") or [])]
        try:
            budget = SprintMetadata.model_validate(bead.get("metadata")).line_budget
            total = sum(DevMetadata.model_validate(child.get("metadata")).line_budget for child in children)
            if budget != total:
                found.append(f"{ident}: line_budget must equal the sum of its children's line_budget")
        except ValidationError:
            found.append(f"{ident}: cannot check line_budget sum until the budgets validate")
    return found


def export_schemas(directory: Path) -> None:
    for name, model in MODELS.items():
        (directory / f"{name}.schema.json").write_text(json.dumps(model.model_json_schema(), indent=2) + "\n")
