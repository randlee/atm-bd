def run(beads):
    actions = []
    for b in beads:
        if b.get("status") == "open" and b.get("assignee") and b.get("metadata", {}).get("template"):
            actions.append({"command": "task.assign", "to": b["assignee"], "template": b["metadata"]["template"]})
    return actions
