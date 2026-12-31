# Calendar lab

Use a separate directory for this exercise. Install Docker Compose, Python 3, uv, make, curl and Ollama. The first run downloads the model and Docker images. Ollama runs on the host. The tools use only a synthetic calendar.

Start Ollama with `make model` in a second terminal if it is not already running. Then run the following.

```sh
make up
make pull
make report
```

The last command runs a two-turn conversation. Read the actual replies and calendar before writing a user report. Model output can vary. Give a fresh coding agent access to this directory and the report. Leave the model and services running.

- `make logs` reads recent Loki events.
- `make inspect TRACE=<id>` retrieves the event, Langfuse observations and conversation checkpoints.
- `make probe REPEAT=3` runs the live scenarios. Add `ONLY=reschedule` to select one.
- `make login` prints the local [Langfuse](http://localhost:3100) credentials.
- `make down` stops the containers and preserves the data volumes.

Use synthetic data only. The services bind to loopback. Credentials, logs and checkpoints live outside the example, in `~/.local/share/calendar-probes` by default. Keep the generated credentials with the matching Docker volumes.
