import json
import re
import sys

import requests
from langgraph.checkpoint.sqlite import SqliteSaver

from probe import HOME, LANGFUSE, LOGS


def decode(value):
    if isinstance(value, str) and value.startswith(("{", "[")):
        return json.loads(value)
    return value


def read_trace(trace):
    if not re.fullmatch("[a-f0-9]{32}", trace):
        raise SystemExit("Use make inspect TRACE=<32-character trace ID>")
    env = dict(line.split("=", 1) for line in (HOME / "lab.env").read_text().splitlines())
    auth = (env["LAB_PUBLIC"], env["LAB_SECRET"])
    query = f'{{service_name="calendar-trial"}} |= "{trace}"'
    logs = requests.get(
        LOGS + "/loki/api/v1/query_range", params={"query": query, "since": "30d"}, timeout=15
    )
    logs.raise_for_status()
    streams = logs.json()["data"]["result"]
    if not streams:
        raise SystemExit("No event found in Loki in the past 30 days")
    event = json.loads(streams[0]["values"][0][1])
    observations = requests.get(
        LANGFUSE + "/api/public/v2/observations",
        auth=auth,
        params={"traceId": trace, "fields": "core,basic,io,usage"},
        timeout=10,
    )
    observations.raise_for_status()
    spans = sorted(observations.json()["data"], key=lambda span: span["startTime"])
    if not spans:
        raise SystemExit("Trace not found yet. Allow a few seconds for ingestion.")
    config = {"configurable": {"thread_id": event["session_id"]}}
    with SqliteSaver.from_conn_string(str(HOME / "state.sqlite")) as saver:
        checkpoints = [
            item.checkpoint["channel_values"]
            for item in saver.list(config)
            if "reply" in (item.checkpoint["updated_channels"] or [])
        ]
    return {
        "log": event,
        "observations": [
            {key: decode(span[key]) for key in ("name", "input", "output")} for span in spans
        ],
        "conversation": [
            {key: state.get(key) for key in ("message", "call", "current", "reply")}
            for state in reversed(checkpoints)
        ],
    }


if __name__ == "__main__":
    print(json.dumps(read_trace(sys.argv[1]), indent=2, ensure_ascii=False))
