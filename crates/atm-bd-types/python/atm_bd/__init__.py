"""Shared atm-bd hook plumbing."""

from importlib.metadata import PackageNotFoundError, version

from atm_bd_types._native import _bead as bead
from atm_bd_types._native import _layer as layer
from atm_bd_types._native import _stack as stack
from atm_bd_types._native import encode_evidence

from .compose import ComposeRefusal, compose, relations

COMMAND_TIMEOUT_SECONDS = 2.5
START_STOP_COMMAND_TIMEOUT_SECONDS = 30
DEFAULT_SYNC_TIMEOUT_SECONDS = 4


def refresh(cache, phase: str, timeout: float = DEFAULT_SYNC_TIMEOUT_SECONDS) -> bool:
    """Sync a phase and report whether its cached snapshot is safe to decide from."""
    report = cache.sync(phase, timeout)
    if report.get("deferred") or report.get("outage") is not None:
        return False

    # Temporary guard until beads-cache bdc-tiu marks ready-base deadline cuts
    # deferred in the sync report. A stale base currently surfaces as a refusal.
    from atm_bd_types import Refusal

    from atm_bd.beads import Cache

    return not isinstance(Cache(phase, cache).list(), Refusal)

try:
    __version__ = version("atm-bd")
except PackageNotFoundError:
    __version__ = None

__all__ = [
    "COMMAND_TIMEOUT_SECONDS",
    "DEFAULT_SYNC_TIMEOUT_SECONDS",
    "START_STOP_COMMAND_TIMEOUT_SECONDS",
    "ComposeRefusal",
    "__version__",
    "bead",
    "compose",
    "encode_evidence",
    "layer",
    "relations",
    "refresh",
    "stack",
]
