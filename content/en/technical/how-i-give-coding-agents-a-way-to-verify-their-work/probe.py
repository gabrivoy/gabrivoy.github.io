import argparse
import json
import os
import time
import uuid
from functools import partial
from pathlib import Path
from urllib.request import Request, urlopen

from langfuse import Langfuse, propagate_attributes
from langgraph.checkpoint.sqlite import SqliteSaver

import baseline
from agent import MODEL, Calendar, build, decide, turn

HOME = Path(os.environ["CALENDAR_HOME"])
LOGS = "http://127.0.0.1:3101"
LANGFUSE = "http://localhost:3100"
OLLAMA = os.environ.get("CALENDAR_OLLAMA", "http://127.0.0.1:11434")
SUITE = json.loads(Path("scenarios.json").read_text())


def check(spec, state, events):
    expected = {key: spec[key] for key in ("intent", "tool", "events")}
    actual = {
        "intent": state["decision"]["intent"],
        "tool": state["call"]["name"],
        "events": [[e[k] for k in ("id", "person", "day", "time")] for e in events],
    }
    errors = [f"{k}: expected {v}, got {actual[k]}" for k, v in expected.items() if actual[k] != v]
    current = state.get("current", {})
    if not events or any(current.get(k) != events[-1][k] for k in ("person", "day", "time")):
        errors.append("checkpoint does not match the last meeting")
    return errors


def emit(event):
    stamp = time.time_ns()
    line = json.dumps(event, ensure_ascii=False)
    with (HOME / "events.jsonl").open("a") as file:
        file.write(line + "\n")
    labels = {"service_name": "calendar", "version": event["version"]}
    payload = {"streams": [{"stream": labels, "values": [[str(stamp), line]]}]}
    req = Request(
        LOGS + "/loki/api/v1/push",
        json.dumps(payload).encode(),
        {"Content-Type": "application/json"},
    )
    with urlopen(req, timeout=5):
        pass


def run_turn(lf, graph, calendar, thread, spec, number, **labels):
    request_id = uuid.uuid4().hex[:12]
    meta = dict(labels, request_id=request_id, turn=str(number))
    started = time.monotonic()
    with (
        lf.start_as_current_observation(
            name="calendar.turn", as_type="agent", input=spec["input"], metadata=meta
        ) as root,
        propagate_attributes(
            session_id=thread,
            trace_name="calendar.turn",
            tags=[labels["version"], labels["scenario"]],
            metadata=meta,
        ),
    ):
        trace = lf.get_current_trace_id()
        event = dict(
            meta,
            service="calendar",
            session_id=thread,
            trace_id=trace,
            model=MODEL,
            trace_url=f"{LANGFUSE}/project/calendar/traces/{trace}",
        )
        try:
            state = turn(graph, thread, spec["input"], calendar, lf)
            events = calendar.list_events()
            errors = check(spec, state, events)
            tool = state["call"]["name"]
            current = state.get("current", {})
            event.update(
                intent=state["decision"]["intent"],
                tool=tool,
                event_count=len(events),
                current_id=current.get("id", ""),
                input_tokens=state["usage"]["input"],
                output_tokens=state["usage"]["output"],
                level="WARN" if errors else "INFO",
                passed=int(not errors),
                failures=errors,
                message=f"{labels['scenario']} · {tool} · {state['reply']}",
            )
            root.update(output={"reply": state["reply"], "calendar": events})
            lf.create_score(
                trace_id=trace,
                name="contract_passed",
                data_type="BOOLEAN",
                value=int(not errors),
                comment="; ".join(errors) or "All checks passed",
            )
        except Exception as exc:
            event.update(level="ERROR", message=str(exc))
            raise
        finally:
            event["duration_ms"] = round((time.monotonic() - started) * 1000)
            emit(event)
    print(f"  {'FAIL' if errors else 'PASS'} {event['message']}  {event['trace_url']}", flush=True)
    for error in errors:
        print(f"       {error}")
    return not errors


def run(args):
    env = dict(line.split("=", 1) for line in (HOME / "lab.env").read_text().splitlines())
    lf = Langfuse(public_key=env["LAB_PUBLIC"], secret_key=env["LAB_SECRET"], base_url=LANGFUSE)
    if not lf.auth_check():
        raise RuntimeError("Check local Langfuse initialization")
    run_id = uuid.uuid4().hex[:10]
    start_ms = time.time_ns() // 1_000_000 - 1000
    print(f"Run {run_id} · {MODEL} · {args.repeat} repetitions")
    scenarios = [args.only] if args.only else SUITE["followups"]
    versions = ["before", "after"] if args.version == "both" else [args.version]
    totals = {(v, s): 0 for v in versions for s in scenarios}
    try:
        with SqliteSaver.from_conn_string(str(HOME / "state.sqlite")) as saver:
            interpret = partial(decide, endpoint=OLLAMA, lf=lf)
            original = {"planner": baseline.plan, "fields": baseline.FIELDS}
            graphs = {
                v: build(saver, interpret, lf, **(original if v == "before" else {}))
                for v in versions
            }
            for i in range(1, args.repeat + 1):
                for scenario in scenarios:
                    followup = SUITE["followups"][scenario]
                    initial = followup.get("initial", SUITE["initial"])
                    for version, graph in graphs.items():
                        thread = f"{run_id}-{version}-{scenario}-{i}"
                        print(thread)
                        calendar = Calendar()
                        results = []
                        for number, spec in enumerate([initial, followup], 1):
                            results.append(
                                run_turn(
                                    lf,
                                    graph,
                                    calendar,
                                    thread,
                                    spec,
                                    number,
                                    version=version,
                                    scenario=scenario,
                                    run_id=run_id,
                                )
                            )
                        totals[version, scenario] += all(results)
    finally:
        lf.flush()
    for (version, scenario), passes in totals.items():
        print(f"{version:7} {scenario:14} {passes}/{args.repeat}")
    end_ms = time.time_ns() // 1_000_000 + 1000
    print(
        f"http://localhost:3000/d/calendar/calendar-probes?var-run={run_id}&from={start_ms}&to={end_ms}"
    )
    return int(any(n != args.repeat for (v, _), n in totals.items() if v == versions[-1]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("version", choices=["before", "after", "both"])
    parser.add_argument("--only", choices=SUITE["followups"])
    parser.add_argument("--repeat", type=int, default=3)
    args = parser.parse_args()
    if args.repeat < 1:
        parser.error("--repeat must be positive")
    raise SystemExit(run(args))
