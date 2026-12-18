"""Validated variables for lite task routes."""

from typing import Annotated, Literal

from atm_bd.models import PhaseVars, SelfCertify
from pydantic import Field, model_validator


class LiteSelfCertify(SelfCertify):
    bd_state: Literal["closed"]
    pr: int = Field(strict=True)
    acknowledgement: str

    @model_validator(mode="after")
    def acknowledgement_matches(self):
        if (
            self.acknowledgement
            != f"I certify {self.bead} is complete at {self.commit}"
        ):
            raise ValueError("acknowledgement must certify the bead and commit")
        return self


class LiteVars(PhaseVars):
    self_certify: LiteSelfCertify | None = None


class ShaEvidence(LiteVars):
    head: str | None = Field(default=None, pattern=r"^[0-9a-f]{40}$")
    sha: str | None = Field(default=None, pattern=r"^[0-9a-f]{40}$")

    @model_validator(mode="after")
    def evidence(self):
        if not (self.head or self.sha or self.self_certify):
            raise ValueError("provide head or sha as a 40-hex commit")
        return self


class Findings(LiteVars):
    sprint: str = Field(min_length=1)
    finding_ids: list[Annotated[str, Field(min_length=1)]] = Field(
        default_factory=list, validation_alias="ids"
    )

    def ids(self) -> list[str]:
        return [self.sprint, *self.finding_ids]


class Refused(LiteVars):
    reason_md: str = Field(min_length=1)
