"""Validated variables for lite task routes."""

from typing import Annotated

from atm_bd.models import PhaseVars
from pydantic import Field, model_validator


class ShaEvidence(PhaseVars):
    head: str | None = Field(default=None, pattern=r"^[0-9a-f]{40}$")
    sha: str | None = Field(default=None, pattern=r"^[0-9a-f]{40}$")

    @model_validator(mode="after")
    def evidence(self):
        if not (self.head or self.sha or self.self_certify):
            raise ValueError("provide head or sha as a 40-hex commit")
        return self


class Findings(PhaseVars):
    sprint: str = Field(min_length=1)
    finding_ids: list[Annotated[str, Field(min_length=1)]] = Field(
        default_factory=list, validation_alias="ids"
    )

    def ids(self) -> list[str]:
        return [self.sprint, *self.finding_ids]


class Refused(PhaseVars):
    reason_md: str = Field(min_length=1)


ReportClose = Assignment = Start = PhaseVars
