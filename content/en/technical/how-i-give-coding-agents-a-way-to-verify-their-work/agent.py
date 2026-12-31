import json
import re
from typing import Literal, TypedDict
from urllib.request import Request, urlopen

from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from pydantic import BaseModel

MODEL = "qwen3:4b-instruct"
PROMPT = """Extract the user's calendar intent. Use create for an additional meeting,
move for corrections to the current meeting, list for questions, and none for
withdrawn requests. Return just the fields supplied in the new message.
Use English weekdays and 24-hour HH:MM. Use empty strings for missing fields."""


class Decision(BaseModel):
    intent: Literal["create", "move", "list", "none"]
    person: str
    day: str
    time: str


class State(TypedDict, total=False):
    message: str
    current: dict
    decision: dict
    usage: dict
    call: dict
    reply: str


def decide(message, current, endpoint, lf):
    messages = [
        {"role": "system", "content": PROMPT},
        {"role": "user", "content": json.dumps({"current": current, "message": message})},
    ]
    payload = {
        "model": MODEL,
        "messages": messages,
        "stream": False,
        "think": False,
        "format": Decision.model_json_schema(),
        "options": {"temperature": 0.2},
    }
    with lf.start_as_current_observation(
        name="interpret request",
        as_type="generation",
        model=MODEL,
        input=messages,
        model_parameters=payload["options"],
    ) as span:
        req = Request(
            endpoint + "/api/chat",
            json.dumps(payload).encode(),
            {"Content-Type": "application/json"},
        )
        with urlopen(req, timeout=120) as response:
            data = json.load(response)
        decision = Decision.model_validate_json(data["message"]["content"]).model_dump()
        usage = {"input": data["prompt_eval_count"], "output": data["eval_count"]}
        span.update(output=decision, usage_details=usage)
        return {"decision": decision, "usage": usage}


def explicit_time(message):
    times = re.findall(
        r"(?<![\w:])(1[0-2]|0?[1-9])(?::([0-5]\d))?\s*([ap])\.?m\b", message, re.IGNORECASE
    )
    if len(times) == 1:
        hour, minute, period = times[0]
        hour = int(hour) % 12 + (12 if period.lower() == "p" else 0)
        return f"{hour:02d}:{minute or '00'}"


def plan(decision, current, message=""):
    intent = decision["intent"]
    if intent in ("none", "list"):
        return {"name": "list_events" if intent == "list" else "none", "args": {}}
    if intent == "move" and not current.get("id"):
        return {"name": "clarify", "args": {}}
    args = current.copy() if intent == "move" else {}
    for field in ("person", "day", "time"):
        if decision[field]:
            args[field] = decision[field]
    if time := explicit_time(message):
        args["time"] = time
    if not all(args.get(key) for key in ("person", "day", "time")):
        return {"name": "clarify", "args": {}}
    return {"name": "reschedule_event" if intent == "move" else "create_event", "args": args}


def build(checkpointer, interpret, lf, *, planner=plan, fields=("id", "person", "day", "time")):
    def classify(state):
        return interpret(state["message"], state.get("current", {}))

    def route(state):
        inputs = {
            "decision": state["decision"],
            "current": state.get("current", {}),
            "message": state["message"],
        }
        with lf.start_as_current_observation(name="select tool", input=inputs) as span:
            call = planner(**inputs)
            span.update(output=call)
            return {"call": call}

    def apply_result(state):
        name = state["call"]["name"]
        if name == "none":
            return {"reply": "No changes made."}
        if name == "clarify":
            return {"reply": "Which meeting, day and time?"}
        result = interrupt(state["call"])
        if name == "list_events":
            return {"reply": json.dumps(result)}
        current = {key: result[key] for key in fields}
        return {
            "current": current,
            "reply": f"Meeting with {result['person']} set for {result['day']} at {result['time']}.",
        }

    graph = StateGraph(State)
    graph.add_node("interpret", classify)
    graph.add_node("route", route)
    graph.add_node("apply_result", apply_result)
    graph.add_edge(START, "interpret")
    graph.add_edge("interpret", "route")
    graph.add_edge("route", "apply_result")
    graph.add_edge("apply_result", END)
    return graph.compile(checkpointer=checkpointer)


class Calendar:
    def __init__(self):
        self.events = {}

    def create_event(self, person, day, time):
        key = f"evt-{len(self.events) + 1}"
        self.events[key] = {"id": key, "person": person, "day": day, "time": time}
        return self.events[key]

    def reschedule_event(self, id, person, day, time):
        if id not in self.events:
            raise KeyError(id)
        self.events[id] = {"id": id, "person": person, "day": day, "time": time}
        return self.events[id]

    def list_events(self):
        return list(self.events.values())


def turn(graph, thread, message, calendar, lf):
    config = {"configurable": {"thread_id": thread}}
    state = graph.invoke({"message": message}, config)
    if state.get("__interrupt__"):
        call = state["__interrupt__"][0].value
        with lf.start_as_current_observation(
            name=call["name"], as_type="tool", input=call["args"]
        ) as span:
            result = getattr(calendar, call["name"])(**call["args"])
            span.update(output=result)
        state = graph.invoke(Command(resume=result), config)
    snapshot = graph.get_state(config)
    if snapshot.next:
        raise RuntimeError("Turn did not finish")
    with lf.start_as_current_observation(
        name="checkpoint", input=state["call"], output=snapshot.values.get("current", {})
    ):
        return snapshot.values
