export CALENDAR_HOME ?= $(if $(wildcard ../../../../hugo.toml),$(abspath ../../../../_notes/calendar),$(HOME)/.local/share/calendar-probes)
export PYTHONDONTWRITEBYTECODE = 1
export LANGSMITH_TRACING = false
export LANGCHAIN_TRACING_V2 = false
export LANGFUSE_TRACING_ENABLED = true
LOCAL_MODEL = $(wildcard $(CALENDAR_HOME)/ollama/ollama)
export CALENDAR_OLLAMA ?= http://127.0.0.1:$(if $(LOCAL_MODEL),11439,11434)
export OLLAMA_HOST = $(CALENDAR_OLLAMA)
export OLLAMA_NO_CLOUD = 1
OLLAMA = $(if $(LOCAL_MODEL),HOME="$(CALENDAR_HOME)" OLLAMA_MODELS="$(CALENDAR_HOME)/models" "$(LOCAL_MODEL)",ollama)
COMPOSE = docker compose --env-file "$(CALENDAR_HOME)/lab.env"
PYTHON = uv run --python 3.12 --with-requirements requirements.txt python
REPEAT ?= 3

.PHONY: up down login model pull before after both probe report logs inspect
up:
	python3 setup_lab.py
	$(COMPOSE) up -d
	@for url in localhost:3100/api/public/health localhost:3101/ready localhost:3000/api/health; do \
		curl --retry 60 --retry-all-errors --retry-delay 2 -fs -o /dev/null "http://$$url" || exit 1; \
	done
	@echo "Grafana http://localhost:3000/d/calendar/calendar-probes"
	@echo "Langfuse http://localhost:3100/project/calendar"

model:
	$(OLLAMA) serve

pull:
	$(OLLAMA) pull qwen3:4b-instruct

down:
	$(COMPOSE) down

login:
	@echo demo@example.com
	@sed -n 's/^LAB_PASSWORD=//p' "$(CALENDAR_HOME)/lab.env"

probe: after

before after both:
	@curl -fs "$(CALENDAR_OLLAMA)/api/tags" | grep -q 'qwen3:4b-instruct' || { echo "Run make model in another terminal, then make pull if needed."; exit 1; }
	$(PYTHON) probe.py $@ --repeat $(REPEAT) $(if $(ONLY),--only $(ONLY))

inspect:
	@$(PYTHON) evidence.py "$(TRACE)"

report:
	@$(PYTHON) report.py

logs:
	@curl -fsSG http://127.0.0.1:3101/loki/api/v1/query_range --data-urlencode 'query={service_name="calendar"}' --data-urlencode 'since=24h' --data-urlencode 'limit=500' | python3 -c 'import sys,json; print("\n".join(line for s in json.load(sys.stdin)["data"]["result"] for _,line in s["values"]))'

.PHONY: control clocks
control clocks:
	@$(PYTHON) controls.py $@
