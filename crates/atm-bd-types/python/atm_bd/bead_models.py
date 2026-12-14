#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pydantic>=2", "pyyaml", "sc-compose>=1.8.0,<2"]
# ///
# pyright: strict
# DO NOT EDIT WITHOUT EXPLICIT USER APPROVAL.
# A bead that fails these models is fixed in the bead, never by changing the models. Report the problem instead.
"""Pydantic models of the schema-type beads. The published JSON Schemas (atm-beads/schemas/) are exported from them.

  bead_schema.py validate <beads.json> <plan.jsonl> <id prefix>      one "<bead>: <field>: <problem>" line per problem
  bead_schema.py export <dir>                                          write <dir>/<name>.schema.json for every model

Exit 0 valid, 5 problems, 2 could not run.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Annotated, ClassVar, Literal, TypeAlias, TypeGuard

from pydantic import (
    AfterValidator,
    AliasChoices,
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)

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
JsonValue: TypeAlias = None | bool | int | float | str | list["JsonValue"] | dict[str, "JsonValue"]
JsonObject: TypeAlias = dict[str, JsonValue]


def is_object_list(value: object) -> TypeGuard[list[object]]:
    return isinstance(value, list)


def is_object_mapping(value: object) -> TypeGuard[dict[object, object]]:
    return isinstance(value, dict)


def is_json_value(value: object) -> TypeGuard[JsonValue]:
    if value is None or isinstance(value, (bool, int, float, str)):
        return True
    if is_object_list(value):
        return all(is_json_value(item) for item in value)
    if is_object_mapping(value):
        for key, item in value.items():
            if not isinstance(key, str) or not is_json_value(item):
                return False
        return True
    return False


def is_json_object(value: object) -> TypeGuard[JsonObject]:
    return is_object_mapping(value) and all(isinstance(key, str) and is_json_value(item) for key, item in value.items())


def json_objects(value: object, *, context: str) -> list[JsonObject]:
    if not is_object_list(value):
        raise ValueError(f"{context} must be a JSON array")
    rows: list[JsonObject] = []
    for row in value:
        if not is_json_object(row):
            raise ValueError(f"{context} must contain only JSON objects")
        rows.append(row)
    return rows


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


class CloseFields(BaseModel):
    """Stamped at pour on every open dev, fix, sanity and QA bead (close_fields.POURED): its close reads no other bead."""

    model_config = ConfigDict(extra="allow")
    role: Literal["dev", "fix", "sanity", "qa"]
    phase: NonEmpty
    sprint: NonEmpty
    sprint_bead: NonEmpty
    stack: NonEmpty
    stack_bead: NonEmpty
    branch: NonEmpty
    worktree: NonEmpty
    pr_target: NonEmpty
    base: NonEmpty
    checked_bead: NonEmpty
    checked_title: NonEmpty
    sanity_bead: str = ""
    qa_bead: NonEmpty
    phase_feature: NonEmpty
    lint_command: NonEmpty
    policy_path: NonEmpty
    max_sanity_rounds: int = Field(ge=1)

    @model_validator(mode="after")
    def names_its_sanity_bead(self) -> CloseFields:
        if not self.sanity_bead and not (self.model_extra or {}).get("quick_fix"):
            raise ValueError("sanity_bead is empty; only a quick-fix QA bead has no sanity bead")
        return self


class LiteCloseFields(BaseModel):
    model_config = ConfigDict(extra="allow")
    role: Literal["dev", "fix", "qa"]
    phase: NonEmpty
    sprint: NonEmpty
    sprint_bead: NonEmpty
    stack: NonEmpty
    stack_bead: NonEmpty
    branch: NonEmpty
    worktree: NonEmpty
    pr_target: NonEmpty
    base: NonEmpty
    checked_bead: NonEmpty
    checked_title: NonEmpty
    qa_bead: NonEmpty
    phase_feature: NonEmpty
    lint_command: NonEmpty
    policy_path: NonEmpty


class TaskBead(Bead):
    """A dev, fix, sanity or QA bead; while it is not closed its metadata carries CloseFields for `close_role`.
    A finding bead (`stamped_at_dispatch`) gets them when the lead dispatches it, so only an in-progress one is checked."""

    close_role: ClassVar[str] = ""
    stamped_at_dispatch: ClassVar[bool] = False
    close_fields_model: ClassVar[type[CloseFields | LiteCloseFields]] = CloseFields

    @model_validator(mode="after")
    def carries_close_fields(self) -> TaskBead:
        status = getattr(self, "status", None)
        if status == "closed" or (self.stamped_at_dispatch and status != "in_progress"):
            return self
        fields = self.close_fields_model.model_validate(self.model_dump().get("metadata"))
        if fields.role != self.close_role:
            raise ValueError(f"metadata.role is {fields.role!r}; a {self.close_role} bead needs {self.close_role!r}")
        return self


class DevBead(TaskBead):
    close_role: ClassVar[str] = "dev"
    metadata: FamilyMetadata


class FixMetadata(FamilyMetadata):
    finding_ref: NonEmpty
    severity: Literal["blocking"]
    reviewer: NonEmpty
    found_at_commit: NonEmpty


class FixBead(TaskBead):
    close_role: ClassVar[str] = "fix"
    metadata: FixMetadata


class SanityMetadata(FamilyMetadata):
    model_config = ConfigDict(extra="allow")
    dev_bead: NonEmpty


class SanityBead(TaskBead):
    """A sanity bead links once to the bead it checks."""

    close_role: ClassVar[str] = "sanity"
    metadata: SanityMetadata

    @model_validator(mode="after")
    def blocks_on_dev_bead(self) -> SanityBead:
        related = self.blocks()
        count = related.count(self.metadata.dev_bead)
        if count == 0:
            raise ValueError(f"missing blocks edge to its sprint {self.metadata.dev_bead}")
        if count > 1:
            raise ValueError(f"multiple blocks edges to {self.metadata.dev_bead}")
        return self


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
    close_role: ClassVar[str] = "qa"
    metadata: QaMetadata


class LiteDevBead(DevBead):
    close_fields_model: ClassVar[type[CloseFields | LiteCloseFields]] = LiteCloseFields


class LiteFixBead(FixBead):
    close_fields_model: ClassVar[type[CloseFields | LiteCloseFields]] = LiteCloseFields


class LiteQaBead(QaBead):
    close_fields_model: ClassVar[type[CloseFields | LiteCloseFields]] = LiteCloseFields


class LitePhaseMetadata(BaseModel):
    model_config = ConfigDict(extra="allow")
    template: NonEmpty
    phase: NonEmpty
    worktree_path: NonEmpty


class LiteAuditMetadata(LitePhaseMetadata):
    base_commit: NonEmpty


class LiteLandMetadata(LitePhaseMetadata):
    action: Literal["land_stack", "create_pr", "complete_pr", "phase_report"]


class LiteTriageMetadata(BaseModel):
    model_config = ConfigDict(extra="allow")
    template: NonEmpty
    phase: NonEmpty
    worktree: NonEmpty
    sprint_bead: NonEmpty
    qa_bead: NonEmpty


class LitePhaseTriageMetadata(LiteAuditMetadata):
    phase_review_bead: NonEmpty
    findings_audit_bead: NonEmpty
    hold_for_children: Literal[True]


class LiteAuditBead(Bead):
    metadata: LiteAuditMetadata


class LiteLandBead(Bead):
    metadata: LiteLandMetadata


class LiteTriageBead(Bead):
    metadata: LiteTriageMetadata | LitePhaseTriageMetadata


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
    close_role: ClassVar[str] = "fix"
    stamped_at_dispatch: ClassVar[bool] = True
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


class LiteLayerRecord(BaseModel):
    model_config = ConfigDict(extra="allow")
    branch: NonEmpty
    pr: int
    head: NonEmpty
    base: NonEmpty


class LiteStackMetadata(BaseModel):
    model_config = ConfigDict(extra="allow")
    trunk: NonEmpty
    stack_number: int | None
    layers: list[LiteLayerRecord]


class LiteStackBead(Bead):
    metadata: LiteStackMetadata


MODELS_BY_STAGE: dict[str, type[Bead]] = {
    "stage:sprint": SprintBead,
    "stage:dev": DevBead,
    "stage:dev-sanity": SanityBead,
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
    "sanity-bead": SanityBead,
    "qa-bead": QaBead,
    "fix-bead": FixBead,
    "finding-bead": FindingBead,
    "stack-bead": StackBead,
    "root-bead": RootBead,
    "gate-bead": GateBead,
}


def problems(bead: JsonObject, model: type[Bead]) -> list[str]:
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


def validate_phase(beads: list[JsonObject], profile: str = "", container_stage: str = "sprint") -> list[str]:
    found: list[str] = []
    lite = {
        "stage:stack": LiteStackBead,
        "stage:dev": LiteDevBead,
        "stage:fix": LiteFixBead,
        "stage:qa": LiteQaBead,
        "stage:audit": LiteAuditBead,
        "stage:land": LiteLandBead,
        "stage:triage": LiteTriageBead,
    }
    for bead in beads:
        raw_labels = bead.get("labels")
        labels = raw_labels if is_object_list(raw_labels) else []
        if "anchor" in labels:
            continue
        bead_id = str(bead.get("id", "?"))
        if re.fullmatch(r".+-phase-[a-z0-9]+", bead_id):
            model = RootBead
        elif re.fullmatch(r".+-phase-[a-z0-9]+\.stack", bead_id):
            model = LiteStackBead if profile == "atm-bd-lite" else StackBead
        elif f"stage:{container_stage}" in labels:
            model = SprintBead
        elif bead.get("issue_type") == "gate":
            model = GateBead
        else:
            labels_value = bead.get("labels")
            labels = labels_value if is_object_list(labels_value) else []
            stages = [label for label in labels if isinstance(label, str) and label.startswith("stage:")]
            model = (
                (lite.get(stages[0]) or MODELS_BY_STAGE.get(stages[0]))
                if len(stages) == 1 and profile == "atm-bd-lite"
                else MODELS_BY_STAGE.get(stages[0])
                if len(stages) == 1
                else None
            )
        if model is None:
            found.append(f"{bead_id}: stage: no model; add a supported stage label")
        else:
            found.extend(
                problem.replace(f"{bead_id}: metadata.", f"{bead_id}: ", 1) for problem in problems(bead, model)
            )
            raw_metadata, raw_labels = bead.get("metadata"), bead.get("labels")
            metadata = raw_metadata if is_json_object(raw_metadata) else {}
            labels = raw_labels if is_object_list(raw_labels) else []
            if bead.get("status") == "closed" and any(stage in labels for stage in ("stage:dev", "stage:fix")):
                for field in ("worktree", "branch", "commit", "pr"):
                    if not metadata.get(field):
                        found.append(f"{bead_id}: {field}: required for a closed bead; record the value on the bead")
            if "stage:qa" in labels and bead.get("status") in ("in_progress", "closed"):
                for field in ("commit", "pr"):
                    if not metadata.get(field):
                        found.append(f"{bead_id}: {field}: required for QA; record the value on the bead")

    by_id = {str(row.get("id")): row for row in beads}
    for bead in beads:
        raw_labels = bead.get("labels")
        labels = raw_labels if is_object_list(raw_labels) else []
        if bead.get("status") != "closed" or not any(stage in labels for stage in ("stage:dev", "stage:fix")):
            continue
        raw_meta = bead.get("metadata")
        meta = raw_meta if is_json_object(raw_meta) else {}
        ledger = by_id.get(str(meta.get("stack_bead")), {})
        raw_ledger = ledger.get("metadata")
        ledger_meta = raw_ledger if is_json_object(raw_ledger) else {}
        raw_layers = ledger_meta.get("layers")
        layers = raw_layers if is_object_list(raw_layers) else []
        layer = next((row for row in layers if is_json_object(row) and row.get("branch") == meta.get("branch")), None)
        if not layer or str(layer.get("pr")) != str(meta.get("pr")) or layer.get("head") != meta.get("commit"):
            found.append(
                f"{bead.get('id')}: commit/pr: evidence differs from the stack layer; record the layer head and PR"
            )
    return found


def load_phase(phase: str) -> list[JsonObject]:
    if not re.fullmatch(r"[a-z0-9]+", phase):
        raise ValueError(f"invalid phase {phase!r}")
    from .bd import Bd

    return json_objects(Bd(Path.cwd()).phase(phase, include_closed=True), context="bd list output")


def main(argv: list[str]) -> int:
    if len(argv) == 3 and argv[:2] == ["validate", "--phase"]:
        found = validate_phase(load_phase(argv[2]))
        if found:
            print("\n".join(found))
        return 5 if found else 0
    if len(argv) == 4 and argv[0] == "validate":
        beads: dict[str, JsonObject] = {}
        for bead in json_objects(json.loads(Path(argv[1]).read_text()), context="bead input"):
            bead_id = bead.get("id")
            if not isinstance(bead_id, str):
                raise ValueError("bead input rows must have a string id")  # noqa: TRY004
            beads[bead_id] = bead
        plan_rows: list[JsonObject] = []
        for line in Path(argv[2]).read_text().splitlines():
            if line.strip():
                row = json.loads(line)
                if not is_json_object(row):
                    raise ValueError("plan rows must be JSON objects")
                plan_rows.append(row)
        found: list[str] = []
        for row in plan_rows:
            sprint = row.get("sprint")
            if not isinstance(sprint, str):
                raise ValueError("plan row sprint must be a string")  # noqa: TRY004
            container = f"{argv[3]}{sprint}"
            for bid, model in ((container, SprintBead), (f"{container}.group-sanity", SanityBead)):
                if bid in beads:
                    found += problems(beads[bid], model)
        print("\n".join(found)) if found else None
        return 5 if found else 0
    if len(argv) == 2 and argv[0] == "export":
        for name, model in MODELS.items():
            Path(argv[1], f"{name}.schema.json").write_text(json.dumps(model.model_json_schema(), indent=2) + "\n")
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[1:]))
    except (OSError, ValueError) as exc:
        print(f"bead_schema: {exc}", file=sys.stderr)
        raise SystemExit(2)
