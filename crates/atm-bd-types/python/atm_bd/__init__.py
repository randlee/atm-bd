"""Core atm-bd Python API."""

from importlib.metadata import PackageNotFoundError, version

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
    "compose",
    "relations",
]
