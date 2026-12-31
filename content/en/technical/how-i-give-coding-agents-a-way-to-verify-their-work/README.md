# Calendar probes

Run the commands from the directory containing this Makefile. You need Docker Compose, make, curl, Python 3, uv and Ollama. The first run downloads Docker images, Python dependencies and a 2.5 GB model. Inference runs on the host. All service ports bind to loopback.

## Start the lab

If Ollama is already serving on port 11434, skip this step. Otherwise run the following in a separate terminal and leave it open.

```sh
make model
```

In the main terminal, start the local services and fetch the model once.

```sh
make up
make pull
make both ONLY=reported REPEAT=1
```

The first Langfuse startup can take a few minutes. The assistant uses Qwen3 4B Instruct to extract an intent and meeting details. Python routes the request, calls a local calendar tool at a LangGraph interrupt, resumes the graph and formats a confirmation. Each two-turn conversation starts with a fresh thread and in-memory calendar. SQLite retains the graph checkpoints. No external calendar is connected.

## Compare the versions

```sh
make both REPEAT=10
make after REPEAT=3
make before ONLY=reported REPEAT=1
```

The last command is expected to fail. The original checkpoint drops the meeting ID. The follow-up creates a second event even if the model understands the correction. The fix preserves the ID, asks for clarification on a move without one and parses a single explicit AM/PM time locally. The lab assumes that time refers to the desired slot. It does not support time zones or complex scheduling instructions. Both versions run the same scenarios, model and prompt.

Each scenario passes only if both turns pass. The checks cover the model intent, tool name, resulting calendar and meeting details in the checkpoint. The report counts successful conversations. Grafana shows the follow-up pass rates separately. Each version runs three times per scenario by default. Model results may vary.

`make before` and `make after` fail on any failed check. `make both` reports both versions and uses the corrected version for its exit status. Infrastructure errors abort the run. Use `ONLY=reschedule`, `another`, `lookup`, `withdraw`, `move-day` or `reported` to narrow the run.

## Check what depends on the model

- `make report` runs the two messages from the Leo example on the fixed agent.
- `make control` injects known structured decisions, including a correct 14:00, into both versions of the LangGraph application. It runs offline.
- `make clocks > my-hours.csv` sends 24 single-turn requests to Qwen and passes each decision to both planners. Compare the time extracted by the model with the time each planner sends to the calendar tool. This check stops before tool execution. Both controls leave telemetry off.
- `make logs` prints the latest 500 calendar events from Loki for the past day.

## Follow one request

1. Open the Grafana link printed at the end of the run. It includes the run ID and exact time range. The [dashboard](http://localhost:3000/d/calendar/calendar-probes) also accepts a run ID or `.*` for all runs in the time window.
2. The table compares the second turn of `reported`. Click a trace ID in the Langfuse column. The Loki panel below it shows every turn. Expand a row to see the structured event and its **Open trace** link.
3. Run `make login` to see the local Langfuse email and password. Sign in at [Langfuse](http://localhost:3100). Open the trace link again if necessary. Allow a few seconds for ingestion.
4. Select **Raw** in the trace. Compare **interpret request**, **select tool**, the tool result and **checkpoint**. The root **calendar.turn** contains the confirmation and calendar contents. **contract_passed** is a programmatic score for that turn.
5. To read the same evidence in a terminal or from a coding agent, use `make inspect TRACE=<trace_id>` with the 32-character ID. It queries Loki for the last 30 days, retrieves the selected trace from Langfuse and shows the conversation's completed turns from SQLite.

A useful LogQL query for missed corrections is

```logql
{service_name="calendar"} | json | intent="move" | tool="create_event"
```

## Local storage

`make down` stops the Compose services and retains their volumes. Restart with `make up`. Stop a foreground Ollama server with Ctrl+C.

The local files live in `_notes/calendar` in the website checkout or `~/.local/share/calendar-probes` in a standalone copy. Keep `lab.env` with its matching volumes. It holds generated credentials. The files `events.jsonl` and `state.sqlite` contain recorded interactions. Keep all three outside the public bundle.

If the lab directory contains its own Ollama binary at `ollama/ollama`, the Makefile uses that binary with port 11439 and local model storage. The dashboard is available to anonymous viewers on this machine. Only use synthetic data.
