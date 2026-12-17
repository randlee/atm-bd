"""Lite-specific bead validation contracts."""

from typing import Annotated, Literal

from atm_bd.models.beads import DELIVERABLES, Bead, IdList, NonEmpty
from pydantic import BaseModel, ConfigDict, Field, StrictInt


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
