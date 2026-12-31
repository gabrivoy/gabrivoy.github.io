FIELDS = ("person", "day", "time")


def plan(decision, current, message):
    intent = decision["intent"]
    if intent in ("none", "list"):
        return {"name": "list_events" if intent == "list" else "none", "args": {}}
    args = current.copy() if intent == "move" else {}
    for field in ("person", "day", "time"):
        if decision[field]:
            args[field] = decision[field]
    if not all(args.get(key) for key in ("person", "day", "time")):
        return {"name": "clarify", "args": {}}
    return {"name": "reschedule_event" if "id" in args else "create_event", "args": args}
