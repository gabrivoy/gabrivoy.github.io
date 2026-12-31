import time
import uuid
from functools import partial

from langfuse import Langfuse, propagate_attributes
from langgraph.checkpoint.sqlite import SqliteSaver

from agent import MODEL, Calendar, build, decide, turn
from probe import HOME, LANGFUSE, OLLAMA, emit

MESSAGES = ["Schedule a meeting with Leo for Thursday at 2 PM.", "Actually, make that 3 PM."]


def main():
    env = dict(line.split("=", 1) for line in (HOME / "lab.env").read_text().splitlines())
    lf = Langfuse(public_key=env["LAB_PUBLIC"], secret_key=env["LAB_SECRET"], base_url=LANGFUSE)
    thread = uuid.uuid4().hex[:12]
    calendar = Calendar()
    with SqliteSaver.from_conn_string(str(HOME / "state.sqlite")) as saver:
        graph = build(saver, partial(decide, endpoint=OLLAMA, lf=lf), lf)
        for number, message in enumerate(MESSAGES, 1):
            meta = dict(request_id=uuid.uuid4().hex[:12], turn=str(number), version="app")
            with (
                lf.start_as_current_observation(
                    name="calendar.turn", as_type="agent", input=message, metadata=meta
                ) as root,
                propagate_attributes(session_id=thread, trace_name="calendar.turn", metadata=meta),
            ):
                started = time.monotonic()
                state = turn(graph, thread, message, calendar, lf)
                root.update(output={"reply": state["reply"], "calendar": calendar.list_events()})
                emit(
                    dict(
                        meta,
                        service="calendar-trial",
                        session_id=thread,
                        trace_id=lf.get_current_trace_id(),
                        model=MODEL,
                        intent=state["decision"]["intent"],
                        tool=state["call"]["name"],
                        event_count=len(calendar.events),
                        level="INFO",
                        message=state["reply"],
                        duration_ms=round((time.monotonic() - started) * 1000),
                    )
                )
                print(message, state["reply"], lf.get_current_trace_id(), sep="\n")
    lf.flush()
    print(calendar.list_events())


if __name__ == "__main__":
    main()
