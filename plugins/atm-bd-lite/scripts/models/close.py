"""Validated common variables for lite task routes."""

from atm_bd.models import PhaseVars


class LiteVars(PhaseVars):
    pass


class ShaEvidence(LiteVars):
    pass


class Findings(LiteVars):
    pass


class Refused(LiteVars):
    pass
