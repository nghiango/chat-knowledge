COMPOSE ?= docker compose

.PHONY: all run up logs status stop down test evaluate evaluate-technical evaluate-agent help

all run: up

up:
	$(COMPOSE) up --build -d --wait
	@printf 'Chat Knowledge is running at http://%s\n' "$$($(COMPOSE) port web 8080)"

logs:
	$(COMPOSE) logs --follow --tail=100

status:
	$(COMPOSE) ps

stop:
	$(COMPOSE) stop

down:
	$(COMPOSE) down

test:
	sh scripts/verify-compose.sh

evaluate:
	rag/.venv/bin/python rag/evaluate.py
	rag/.venv/bin/python rag/evaluate_answers.py


evaluate-technical:
	$(COMPOSE) exec -T rag python evaluate_technical.py

evaluate-agent:
	$(COMPOSE) exec -T rag python evaluate_answers.py --agentic
	$(COMPOSE) exec -T rag python evaluate_technical.py --agentic

help:
	@printf '%s\n' \
	  'make          Build and start React, Spring and Python in Docker' \
	  'make logs     Follow service logs' \
	  'make status   Show service health and ports' \
	  'make stop     Stop services' \
	  'make down     Remove containers and keep library data' \
	  'make evaluate-agent  Check agentic evidence and Java questions' \
	  'make evaluate-technical  Check the running Java study library' \
	  'make evaluate Run native retrieval and answer checks' \
	  'make test     Verify an isolated stack (WITH_OLLAMA=1 for inference)'
