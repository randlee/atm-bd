"""Validated common variables for lite task routes."""

from atm_bd.models import PhaseVars
from pydantic import Field, model_validator


class LiteVars(PhaseVars):
    pass


class ShaEvidence(LiteVars):
    head: str | None = Field(default=None, pattern=r"^[0-9a-f]{40}$")
    sha: str | None = Field(default=None, pattern=r"^[0-9a-f]{40}$")

    @model_validator(mode="after")
    def evidence(self):
        if not (self.head or self.sha):
            raise ValueError("provide head or sha as a 40-hex commit")
        return self


class Findings(LiteVars):
    sha: str | None = Field(default=None, pattern=r"^[0-9a-f]{40}$")

    @model_validator(mode="after")
    def certified_evidence(self):
        if self.certify and not self.sha:
            raise ValueError("provide sha as a 40-hex commit")
        return self


class Refused(LiteVars):
    pass
