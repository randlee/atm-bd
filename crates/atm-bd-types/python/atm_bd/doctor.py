"""Shared ATM doctor adapter for lite task hooks and cron."""

import json
from pathlib import Path
from typing import cast

from atm_bd_types import ErrorId, Finding, Hook, Refusal, load_phase_config


def doctor_reply(raw: str, repo: Path | None = None) -> dict | None:
    try:
        request = json.loads(raw)
    except (ValueError, TypeError):
        return None
    if not isinstance(request, dict) or request.get("hook") != "doctor":
        return None
    try:
        from atm_bd import atm
        from atm_bd.cli import _load_profile, _profile_roster_findings

        root = (repo or Path.cwd()).resolve()
        phase = request.get("phase")
        if not isinstance(phase, str) or not phase or Path(phase).name != phase or phase in (".", ".."):
            raise ValueError("doctor phase must be a single name")
        config = load_phase_config(str(root / ".atm-bd" / f"phase-{phase}.toml"))
        if isinstance(config, Refusal):
            return {"success": False, "message": config.message(), "findings": []}
        loaded = _load_profile(config, root)
        findings = loaded.profile.validate(loaded.context)
        roster_result = atm.read_team_roles(config.team, config.phase, root, identity=config.phase_lead)
        roster = None if isinstance(roster_result, Refusal) else roster_result
        lead_finding = atm.validate_phase_lead(config, root, roster) if roster is not None else None
        if lead_finding is not None:
            lead_finding = cast(Refusal, lead_finding)
            if lead_finding.id != ErrorId.PHASE_LEAD_NOT_ON_TEAM:
                return {"success": False, "message": lead_finding.message(Hook.START), "findings": []}
            findings.append(Finding(lead_finding.message(Hook.START), False))
        roster_findings = _profile_roster_findings(config, roster)
        findings.extend(roster_findings)
        if isinstance(roster_result, Refusal):
            refusal = cast(Refusal, roster_result)
            findings.append(Finding(f"roster check skipped: {refusal.message()}", False))
        rows = [
            {
                "severity": "error" if finding.blocking else "warning",
                "code": str(finding.id),
                "message": f"Finding {finding.id}",
            }
            for finding in findings
        ]
        return {"success": not any(finding.blocking for finding in findings), "message": "ok", "findings": rows}
    except Exception as error:  # noqa: BLE001 - ATM doctor needs a valid reply for profile errors.
        return {"success": False, "message": str(error), "findings": []}
