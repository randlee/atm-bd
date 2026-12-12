from pathlib import Path
from typing import Any

PR_CREATE_TEMPLATE: Path
QA_KIT: Path
COMMAND_TIMEOUT_SECONDS: float
START_STOP_COMMAND_TIMEOUT_SECONDS: float
__version__: str | None
__all__ = [
    "COMMAND_TIMEOUT_SECONDS",
    "PR_CREATE_TEMPLATE",
    "QA_KIT",
    "START_STOP_COMMAND_TIMEOUT_SECONDS",
    "__version__",
    "relations",
]

def relations(sidecar: Path, variables: dict[str, Any]) -> list[dict[str, str]]: ...
