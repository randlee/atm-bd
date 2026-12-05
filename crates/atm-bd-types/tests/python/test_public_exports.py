from __future__ import annotations

import atm_bd
from atm_bd_types._native import _bead, _layer, _stack, encode_evidence


def test_bead_helpers_are_exported_from_atm_bd_as_native_aliases() -> None:
    assert atm_bd.bead is _bead
    assert atm_bd.layer is _layer
    assert atm_bd.stack is _stack
    assert atm_bd.encode_evidence is encode_evidence
