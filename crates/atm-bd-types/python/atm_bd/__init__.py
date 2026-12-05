"""Shared atm-bd hook plumbing."""

from importlib.metadata import PackageNotFoundError, version

from atm_bd_types import ErrorId, Refusal
from atm_bd_types._native import _bead as bead
from atm_bd_types._native import _layer as layer
from atm_bd_types._native import _stack as stack
from atm_bd_types._native import encode_evidence

from .compose import ComposeRefusal, compose, relations

COMMAND_TIMEOUT_SECONDS = 2.5
START_STOP_COMMAND_TIMEOUT_SECONDS = 30
DEFAULT_SYNC_TIMEOUT_SECONDS = 4


def refresh(cache, phase: str, timeout: float = DEFAULT_SYNC_TIMEOUT_SECONDS) -> bool | Refusal:
    """Sync a phase; return false only when a deadline cut makes it unsafe to decide."""
    report = cache.sync(phase, timeout)
    outage = report.get("outage")
    if outage is not None:
        reason = outage.get("last_error") if isinstance(outage, dict) else str(outage)
        return Refusal(ErrorId.CACHE_UNAVAILABLE, phase=phase, reason=reason or "backend outage")
    if report.get("deferred"):
        return False

    # Temporary guard until beads-cache bdc-tiu marks ready-base deadline cuts
    # deferred in the sync report. A stale base currently surfaces as a refusal.
    from atm_bd.beads import Cache

    listed = Cache(phase, cache).list()
    if isinstance(listed, Refusal):
        # Until bdc-tiu reports ready-base cuts as deferred, its stale-base refusal
        # carries this stable native code. Do not treat other refusals as deferrals.
        if "BD_CACHE.BD_UNAVAILABLE" in listed.message():
            return False
        return listed
    return True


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
    "refresh",
    "relations",
    "stack",
]
