"""Public protocol replies shared by hooks from every atm-bd profile."""

import json


def answer_doctor(request: str | dict) -> dict | None:
    """Answer ATM's doctor request without running profile or bd checks."""
    try:
        value = json.loads(request) if isinstance(request, str) else request
    except (ValueError, TypeError):
        return None
    if not isinstance(value, dict) or value.get("hook") != "doctor":
        return None
    return {"success": True, "message": "ok", "findings": []}
