"""Core atm-bd Python API."""

from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from .relations import relations

PR_CREATE_TEMPLATE = Path(__file__).resolve().parent / "templates" / "pr-create.md.j2"
# Shared QA kit: QA bead, finding bead and findings JSON schemas and templates, used by every profile.
QA_KIT = Path(__file__).resolve().parent / "qa"

COMMAND_TIMEOUT_SECONDS = 2.5
START_STOP_COMMAND_TIMEOUT_SECONDS = 30

try:
    __version__ = version("atm-bd")
except PackageNotFoundError:
    __version__ = None

__all__ = [
    "COMMAND_TIMEOUT_SECONDS",
    "PR_CREATE_TEMPLATE",
    "QA_KIT",
    "START_STOP_COMMAND_TIMEOUT_SECONDS",
    "__version__",
    "relations",
]
