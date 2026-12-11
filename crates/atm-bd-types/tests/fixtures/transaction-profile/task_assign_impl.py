def handle(bead, caller):
    if not any(l.startswith("stage:") for l in bead.get("labels", [])):
        return {"result": "not-applicable"}
    return {"result": "pass-through"} if bead.get("assignee") == caller else {"result": "refused"}
