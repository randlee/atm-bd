"""The shipped bead schemas must match the models that generate them."""

from pathlib import Path

import pytest
from atm_bd.models.beads import export_schemas

ROOT = Path(__file__).resolve().parents[4]
MIRRORS = (
    ".claude/skills/atm-beads/schemas",
    ".codex/skills/atm-beads/schemas",
    ".cursor/skills/atm-beads/schemas",
    "crates/atm-bd-types/python/atm_bd/skills/atm-beads/schemas",
)


@pytest.mark.parametrize("mirror", MIRRORS)
def test_shipped_schemas_match_export(tmp_path, mirror):
    export_schemas(tmp_path)
    expected = {path.name for path in tmp_path.glob("*.schema.json")}
    directory = ROOT / mirror
    actual = {path.name for path in directory.glob("*.schema.json")}
    command = (
        "uv run --project crates/atm-bd-types --frozen --no-sync python -c "
        f"'from pathlib import Path; from atm_bd.models.beads import export_schemas; export_schemas(Path(\"{mirror}\"))'"
    )
    assert actual == expected, (
        f"{directory}: missing {sorted(expected - actual)}, extra {sorted(actual - expected)}; "
        f"regenerate with: {command}"
    )
    for name in sorted(expected):
        path = directory / name
        assert path.read_bytes() == (tmp_path / name).read_bytes(), f"{path} is stale; regenerate with: {command}"
