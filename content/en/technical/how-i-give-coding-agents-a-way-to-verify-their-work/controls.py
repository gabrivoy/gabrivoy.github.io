import csv
import sys
from unittest.mock import MagicMock

from langgraph.checkpoint.memory import InMemorySaver

import baseline
from agent import Calendar, build, decide, plan, turn
from probe import OLLAMA

VERSIONS = {"before": {"planner": baseline.plan, "fields": baseline.FIELDS}, "after": {}}


def replay():
    move = {"intent": "move", "person": "Leo", "day": "Thursday", "time": "15:00"}
    assert plan(move, {})["name"] == "clarify"
    for first_time in ("14:00", "20:00"):
        for version, settings in VERSIONS.items():
            decisions = iter(
                [
                    {"intent": "create", "person": "Leo", "day": "Thursday", "time": first_time},
                    {"intent": "move", "person": "", "day": "", "time": "15:00"},
                ]
            )

            def interpret(message, current, decisions=decisions):
                return {"decision": next(decisions)}

            lf = MagicMock()
            graph = build(InMemorySaver(), interpret, lf, **settings)
            calendar = Calendar()
            turn(
                graph, "control", "Schedule a meeting with Leo for Thursday at 2 PM.", calendar, lf
            )
            state = turn(graph, "control", "Actually, make that 3 PM.", calendar, lf)
            times = [e["time"] for e in calendar.list_events()]
            print(first_time, version, state["call"]["name"], times)
            if version == "before":
                assert times == [first_time, "15:00"]
            else:
                assert times == ["15:00"] and state["current"]["id"] == "evt-1"


def clock_sweep():
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["input", "expected", "intent", "model_time", "before_time", "after_time"])
    for hour in range(24):
        clock = f"{hour % 12 or 12} {'AM' if hour < 12 else 'PM'}"
        message = f"Schedule a meeting with Leo for Thursday at {clock}."
        raw = decide(message, {}, OLLAMA, MagicMock())["decision"]
        times = [fn(raw, {}, message)["args"].get("time", "") for fn in (baseline.plan, plan)]
        writer.writerow([clock, f"{hour:02d}:00", raw["intent"], raw["time"], *times])
        sys.stdout.flush()


if __name__ == "__main__":
    {"control": replay, "clocks": clock_sweep}[sys.argv[1]]()
