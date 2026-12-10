def handle(bead):
    stage = next((l for l in bead.get("labels", []) if l.startswith("stage:")), None)
    match stage:
        case (
            "stage:dev"
            | "stage:plan"
            | "stage:fix"
            | "stage:qa"
            | "stage:review"
            | "stage:triage"
            | "stage:audit"
            | "stage:land"
        ):
            return {"result": "handled", "atm-action": [{"command": "cron.trigger"}]}
        case _:
            return {"result": "not-applicable"}
