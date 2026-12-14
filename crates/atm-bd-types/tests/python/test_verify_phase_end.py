import json
from types import SimpleNamespace

import pytest
from atm_bd import cli
from atm_bd.profile import CoreProfile
from atm_bd_lite import PhaseProfile


def test_lite_validate_reports_missing_phase_end(tmp_path, monkeypatch):
    ctx = SimpleNamespace(config=SimpleNamespace(phase="p"), beads_repo=tmp_path)
    monkeypatch.setattr("atm_bd_lite.require_skills", lambda repo: None)
    monkeypatch.setattr(CoreProfile, "validate", lambda self, ctx: [])
    monkeypatch.setattr("atm_bd_lite.phase._raw", lambda path: {"root": "p-root"})
    monkeypatch.setattr("atm_bd_lite.Bd.phase", lambda self, phase, **kwargs: [{"id": "p-root"}])
    findings = PhaseProfile().validate(ctx)
    assert len(findings) == 1 and findings[0].blocking
    assert "PHASE_END_MISSING" in findings[0].id and "sc-compose bead attach" in findings[0].id


def test_static_plan_checks_phase_end_without_live_services(tmp_path, monkeypatch, capsys):
    config = SimpleNamespace(phase="p", integration_branch="integrate/phase-p")
    ctx = SimpleNamespace(config=config, beads_repo=tmp_path)
    monkeypatch.setattr(cli, "_load", lambda *args: SimpleNamespace(context=ctx, profile=PhaseProfile()))
    monkeypatch.setattr("atm_bd_lite.phase._raw", lambda path: {"root": "t-phase-p", "plan": "index.jsonl"})
    (tmp_path / "index.jsonl").write_text("")
    rows = [
        {"id": "t-phase-p", "status": "closed", "metadata": {"phase": "p", "integration_branch": "integrate/phase-p"}},
    ]
    export = tmp_path / "phase-p.beads.jsonl"
    export.write_text("".join(json.dumps(row) + "\n" for row in rows))
    with pytest.raises(cli.CommandFailure, match="PHASE_END_MISSING.*sc-compose bead attach"):
        cli.verify("p", cwd=tmp_path, plan=export)
    rows.append({"id": "t-phase-p.end-report", "parent": "t-phase-p", "status": "open", "issue_type": "gate"})
    export.write_text("".join(json.dumps(row) + "\n" for row in rows))
    cli.verify("p", cwd=tmp_path, plan=export)
    assert "live roster, version and bd skipped" in capsys.readouterr().out
