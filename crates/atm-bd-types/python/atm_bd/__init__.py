"""Shared atm-bd hook plumbing."""

from importlib.metadata import PackageNotFoundError, version

from atm_bd_types._native import _bead as bead
from atm_bd_types._native import _layer as layer
from atm_bd_types._native import _stack as stack
from atm_bd_types._native import encode_evidence

from .compose import ComposeRefusal, compose, relations

COMMAND_TIMEOUT_SECONDS = 2.5
START_STOP_COMMAND_TIMEOUT_SECONDS = 30

try:
    __version__ = version("atm-bd")
except PackageNotFoundError:
    __version__ = None

__all__ = [
    "COMMAND_TIMEOUT_SECONDS",
    "START_STOP_COMMAND_TIMEOUT_SECONDS",
    "ComposeRefusal",
    "__version__",
    "bead",
    "compose",
    "encode_evidence",
    "layer",
    "relations",
    "stack",
]
