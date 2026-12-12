"""collect() reproduces the checked-in phase.json golden byte for byte (abd-au6.1)."""

import json
import os
from pathlib import Path

import pytest
from atm_bd import phase_report

REPO = Path(__file__).resolve().parents[4]
FIXTURE = REPO / "plugins/atm-bd-lite/tests/fixtures/phase-report"


def _write_tool(path: Path, body: str) -> None:
    path.write_text(
        "#!/usr/bin/env python3\nimport os, pathlib, sys\nroot = pathlib.Path(os.environ['PHASE_FIXTURE'])\n" + body
    )
    path.chmod(0o755)


@pytest.fixture
def fixture_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    bindir = tmp_path / "bin"
    bindir.mkdir()
    _write_tool(
        bindir / "bd",
        "if sys.argv[1] == 'list': print((root / 'beads.json').read_text())\n"
        "elif sys.argv[1] == 'history': print((root / ('history-' + sys.argv[2] + '.json')).read_text())\n",
    )
    _write_tool(
        bindir / "atm",
        "if sys.argv[1:3] == ['task', 'history']: print((root / 'tasks.json').read_text())\n"
        "elif sys.argv[1] == 'members': print((root / 'roster.json').read_text())\n",
    )
    home = tmp_path / "home"
    (home / ".atm/logs").mkdir(parents=True)
    (home / ".atm/logs/atm.log.jsonl").write_text((FIXTURE / "atm.log.jsonl").read_text())
    monkeypatch.setenv("PATH", f"{bindir}:{os.environ['PATH']}")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("PHASE_FIXTURE", str(FIXTURE))
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1780394400")
    return tmp_path


def test_collect_is_byte_identical_to_golden(fixture_env: Path) -> None:
    result = phase_report.collect(fixture_env, "atm-bd", "p7", "p7")
    golden = (FIXTURE / "expected.json").read_bytes()
    assert (json.dumps(result, indent=2) + "\n").encode() == golden


def test_unknown_root_is_refused_with_remedy(fixture_env: Path) -> None:
    with pytest.raises(phase_report.CollectError) as err:
        phase_report.collect(fixture_env, "atm-bd", "p7", "nope")
    assert "nope" in err.value.reason
    assert err.value.remedy == "pass the id of an existing phase root bead"
