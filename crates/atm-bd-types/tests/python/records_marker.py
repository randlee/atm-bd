"""Collection check: every test names the existing REQ/ADR records it verifies with @pytest.mark.records."""

from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[4]
RECORDS = {path.stem for kind in ("requirements", "adr") for path in (REPO / "docs/atm-bd" / kind).glob("*.md")}
ALLOWLIST = Path(__file__).with_name("records-allowlist.txt")  # files not yet marked; it only shrinks


def check(items, under: Path) -> None:
    allowed = {line.strip() for line in ALLOWLIST.read_text().splitlines() if line.strip()}
    errors, marked = [], {}
    for item in items:
        path = Path(str(item.path)).resolve()
        if under not in path.parents:
            continue
        name = path.relative_to(REPO).as_posix()
        ids = [record for marker in item.iter_markers("records") for record in marker.args]
        marked.setdefault(name, []).append(bool(ids))
        if name in allowed:
            continue
        if not ids:
            errors.append(f"RECORDS_MARKER_MISSING: {item.nodeid}: add @pytest.mark.records(<id>, ...) naming its records")
        errors += [
            f"RECORDS_ID_UNKNOWN: {item.nodeid}: {record} has no file under docs/atm-bd/requirements or "
            "docs/atm-bd/adr; name an existing record"
            for record in ids
            if record not in RECORDS
        ]
    errors += [
        f"RECORDS_ALLOWLIST_STALE: {name} is fully marked; delete its line from {ALLOWLIST}"
        for name in sorted(allowed)
        if marked.get(name) and all(marked[name])
    ]
    if errors:
        raise pytest.UsageError("\n".join(errors))
