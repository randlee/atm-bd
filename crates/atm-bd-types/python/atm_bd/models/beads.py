from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Annotated, Literal

from pydantic import AfterValidator, AliasChoices, BaseModel, ConfigDict, Field, ValidationError, field_validator

# the description holds a numbered '## Deliverables' list starting at 1
DELIVERABLES = r"(?m)^## Deliverables\s*\n(?:\s*\n)*\s*1[.)]\s+\S"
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


class SprintMetadata(BaseModel):
    model_config = ConfigDict(extra="allow")
    requirements: IdList
    adrs: IdList
    worktree: NonEmpty
    branch: NonEmpty
    pr_target: NonEmpty
    difficulty: Literal["hard", "normal", "fast"]
    line_budget: int = Field(frozen=True)


class SprintBead(Bead):
    """A stage:sprint container: the plan fields; its dev, sanity and qa beads are poured under it."""

    description: Annotated[str, Field(pattern=DELIVERABLES)]
    acceptance_criteria: NonEmpty
    metadata: SprintMetadata


class FamilyMetadata(BaseModel):
    model_config = ConfigDict(extra="allow")
    branch: NonEmpty
    worktree: NonEmpty
    pr_target: NonEmpty
    difficulty: Literal["hard", "normal", "fast"]


class TaskBead(Bead):
    pass


class DevMetadata(FamilyMetadata):
    line_budget: int = Field(frozen=True)


class DevBead(TaskBead):
    metadata: DevMetadata


class FixMetadata(DevMetadata):
    finding_ref: NonEmpty
    severity: Literal["blocking", "important", "minor"]
    reviewer: NonEmpty
    found_at_commit: NonEmpty


class FixBead(TaskBead):
    metadata: FixMetadata


class QaMetadata(FamilyMetadata):
    checked_bead: NonEmpty
    round: int = Field(ge=1)
    reviewers_round1: Annotated[
        list[Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]*$")]],
        Field(min_length=1, json_schema_extra={"uniqueItems": True}),
    ]

    @field_validator("reviewers_round1")
    @classmethod
    def unique_reviewers(cls, reviewers: list[str]) -> list[str]:
        if len(set(reviewers)) != len(reviewers):
            raise ValueError("duplicate reviewer identities")
        return reviewers


class QaBead(TaskBead):
    metadata: QaMetadata


class RootMetadata(BaseModel):
    model_config = ConfigDict(extra="allow")
    integration_branch: NonEmpty


class RootBead(Bead):
    metadata: RootMetadata


class GateBead(Bead):
    pass


class FindingMetadata(BaseModel):
    model_config = ConfigDict(extra="allow")
    severity: Literal["blocking", "important", "minor"]
    reviewer: NonEmpty
    found_at_commit: NonEmpty


class FindingBead(TaskBead):
    metadata: FindingMetadata


class LayerRecord(BaseModel):
    model_config = ConfigDict(extra="allow")
    branch: NonEmpty
    pr: int
    head: NonEmpty
    base: NonEmpty
    linked: bool


class StackMetadata(BaseModel):
    model_config = ConfigDict(extra="allow")
    trunk: NonEmpty
    stack_number: int | None
    layers: list[LayerRecord]


class StackBead(Bead):
    metadata: StackMetadata


MODELS_BY_STAGE: dict[str, type[Bead]] = {
    "stage:sprint": SprintBead,
    "stage:dev": DevBead,
    "stage:qa": QaBead,
    "stage:fix": FixBead,
    "stage:finding": FindingBead,
    "stage:stack": StackBead,
    "stage:plan": Bead,
    "stage:plan-review": Bead,
    "stage:review": Bead,
    "stage:subtask": Bead,
    "stage:plan-hardening": Bead,
    "stage:plan-finding": Bead,
}
MODELS: dict[str, type[Bead]] = {
    "sprint-bead": SprintBead,
    "dev-bead": DevBead,
    "qa-bead": QaBead,
    "fix-bead": FixBead,
    "finding-bead": FindingBead,
    "stack-bead": StackBead,
    "root-bead": RootBead,
    "gate-bead": GateBead,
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


def validate_phase(beads: list[dict]) -> list[str]:
    found = []
    roots = [b["id"] for b in beads if re.fullmatch(r".+-phase-[a-z0-9]+", str(b.get("id", "")))]
    by_id = {b["id"]: b for b in beads if isinstance(b.get("id"), str)}

    def phase_root(bead):
        parent, seen = bead.get("parent"), set()
        while isinstance(parent, str) and parent not in seen:
            if parent in roots:
                return parent
            seen.add(parent)
            parent = by_id.get(parent, {}).get("parent")
        return None

    for bead in beads:
        ident, labels = bead.get("id", "?"), bead.get("labels") or []
        if "anchor" in labels:
            continue
        root = phase_root(bead)
        if root and not str(ident).startswith(root + "."):
            found.append(f"{ident}: id must start with {root}.; re-pour the bead under the phase root")
        stages = [label for label in labels if isinstance(label, str) and label.startswith("stage:")]
        model = (
            RootBead
            if ident in roots
            else GateBead
            if bead.get("issue_type") == "gate"
            else MODELS_BY_STAGE.get(stages[0])
            if len(stages) == 1
            else None
        )
        found.extend(problems(bead, model) if model else [f"{ident}: no model"])
        if model is SprintBead:
            children = [
                b
                for b in beads
                if b.get("parent") == ident and any(x in (b.get("labels") or []) for x in ("stage:dev", "stage:fix"))
            ]
            budgets = [(b.get("metadata") or {}).get("line_budget") for b in children]
            budget = (bead.get("metadata") or {}).get("line_budget")
            if (
                all(type(n) is int for n in budgets)
                and type(budget) is int
                and budget != sum(n for n in budgets if isinstance(n, int))
            ):
                found.append(f"{ident}: line_budget must equal the sum of its children's line_budget")
    return found


def export_schemas(directory: Path) -> None:
    for name, model in MODELS.items():
        (directory / f"{name}.schema.json").write_text(json.dumps(model.model_json_schema(), indent=2) + "\n")
