from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parents[1]
DIAGRAM_PATHS = {
    "task-assign": ROOT / "diagrams/task-assign.yaml",
    "task-close": ROOT / "diagrams/task-close.yaml",
}


@pytest.mark.parametrize(
    ("diagram", "edge"),
    [
        ("task-assign", "stage-dev-fix"),
        ("task-assign", "stage-qa"),
        ("task-assign", "stage-land"),
        ("task-assign", "stage-unmapped"),
        ("task-close", "inline-compat"),
        ("task-close", "template-vars"),
        ("task-close", "invalid-template-evidence"),
    ],
    ids=[
        "stage-dev-fix",
        "stage-qa",
        "stage-land",
        "stage-unmapped",
        "inline-compat",
        "template-vars",
        "invalid-template-evidence",
    ],
)
def test_diagram_edge_is_present(diagram: str, edge: str) -> None:
    path = DIAGRAM_PATHS[diagram]
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert any(
        candidate.get("id") == edge
        for decision in data["decisions"]
        for candidate in decision["edges"]
    )
