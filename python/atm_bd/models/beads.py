"""Stable, permissive shared bead groups."""

from __future__ import annotations

import json
import re
import sys
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, StrictBool, StrictInt, ValidationError, model_validator

SCHEMA_VERSION = "1.0.0"


class Group(BaseModel):
    model_config = ConfigDict(extra="allow")


class Dependency(Group):
    type: str | None = Field(default=None, validation_alias=AliasChoices("type", "dependency_type"))
    depends_on_id: str | None = Field(default=None, validation_alias=AliasChoices("depends_on_id", "id"))


class Branch(Group):
    branch: str | None = None
    pr_target: str | None = None
    base: str | None = None
    worktree: str | None = None


class Work(Group):
    difficulty: Literal["hard", "normal", "fast"] | None = None
    line_budget: StrictInt | None = Field(default=None, frozen=True)


class Sprint(Group):
    requirements: list[str] | None = None
    adrs: list[str] | None = None
    acceptance_criteria: str | None = None


class Review(Group):
    checked_bead: str | None = None
    round: StrictInt | None = Field(default=None, ge=1)
    dev_bead: str | None = None


class Finding(Group):
    severity: Literal["blocking", "important", "minor"] | None = None
    reviewer: str | None = None
    found_at_commit: str | None = None
    finding_ref: str | None = None


class Root(Group):
    integration_branch: str | None = None


class Layer(Group):
    branch: str | None = None
    pr: StrictInt | None = None
    head: str | None = None
    base: str | None = None
    linked: StrictBool | None = None


class Stack(Group):
    trunk: str | None = None
    stack_number: StrictInt | None = None
    layers: list[Layer] | None = None


class Metadata(Branch, Work, Sprint, Review, Finding, Root, Stack):
    phase: str | None = None


class Bead(Group):
    id: str
    title: str | None = None
    status: str | None = None
    labels: list[str] | None = None
    assignee: str | None = None
    dependencies: list[Dependency] | None = None
    metadata: Metadata | None = None
    acceptance_criteria: str | None = None

    @model_validator(mode="after")
    def phase_matches_id(self):
        match = re.search(r"-phase-([a-z0-9]+)(?:[.-]|$)", self.id)
        if (
            self.metadata
            and "phase" in self.metadata.model_fields_set
            and match
            and self.metadata.phase != match.group(1)
        ):
            raise ValueError("metadata.phase must match the phase in id")
        return self

    def blocks(self) -> list[str]:
        return [d.depends_on_id for d in self.dependencies or [] if d.type == "blocks" and d.depends_on_id is not None]


# Compatibility names retain the shared contract for existing consumers.
FamilyMetadata = DevMetadata = FixMetadata = SprintMetadata = QaMetadata = FindingMetadata = RootMetadata = Metadata
SprintBead = DevBead = FixBead = QaBead = FindingBead = RootBead = Bead
MODELS = {f"{kind}-bead": Bead for kind in ("sprint", "dev", "qa", "fix", "finding", "stack", "root", "gate")}


def problems(bead: dict, model: type[Bead]) -> list[str]:
    try:
        model.model_validate(bead)
    except ValidationError as exc:
        return [
            f"{bead.get('id', '?')}: {'.'.join(str(p) for p in e['loc'])}: {e['msg']}"
            + ("; provide the bead id" if e["loc"] == ("id",) and e["type"] == "missing" else "")
            for e in exc.errors()
        ]
    return []


def validate_phase(
    beads: list[dict],
    root: str | None = None,
    models: dict[str, type[Bead]] | None = None,
    match: list[str] | None = None,
    phase: str = "",
) -> list[str]:
    found = [issue for bead in beads if "id" not in bead for issue in problems(bead, Bead)]
    selected = {
        bead.get("id")
        for bead in beads
        if not root or bead.get("id") == root or str(bead.get("id", "")).startswith((root + ".", root + "-"))
    }
    if match:
        selected.update(
            bead["id"]
            for bead in beads
            if isinstance(bead.get("id"), str)
            and any(fnmatchcase(bead["id"], pattern.replace("{phase}", phase)) for pattern in match)
        )
    if root:
        count = len(selected - {root, None})
        print(f"Selected {count} non-root beads under {root}")
        if not count:
            found.append(f"{root}: no non-root beads selected; re-pour beads under the phase prefix")
        phase = phase or root.partition("-phase-")[2]
        for bead in beads:
            if bead.get("id") and bead["id"] not in selected and f"phase-{phase}" in (bead.get("labels") or []):
                print(f"PLAN WARNING: {bead['id']}: phase bead outside prefix; re-pour under {root}", file=sys.stderr)
    for bead in beads:
        if "id" not in bead or bead.get("id") not in selected:
            continue
        metadata = bead.get("metadata") or {}
        if phase and "phase" in metadata and metadata["phase"] != phase:
            found.append(f"{bead['id']}: metadata.phase must be {phase}; correct the bead phase")
        labels = bead.get("labels") or []
        if "anchor" in labels or bead.get("status") == "closed":
            continue
        stages = [label for label in labels if label.startswith("stage:")]
        stage = "stage:root" if bead.get("id") == root else stages[0] if len(stages) == 1 else ""
        found.extend(problems(bead, (models or {}).get(stage, Bead)))
    return found


def export_schemas(directory: Path) -> None:
    for name, model in MODELS.items():
        (directory / f"{name}.schema.json").write_text(json.dumps(model.model_json_schema(), indent=2) + "\n")
