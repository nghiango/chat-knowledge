COMPOSE ?= docker compose

.PHONY: all run up logs status stop down test evaluate evaluate-technical evaluate-agent evaluate-hierarchy evaluate-understanding evaluate-report evaluate-advanced evaluate-cross evaluate-embeddings help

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


evaluate-advanced:
	@mkdir -p reports
	$(COMPOSE) exec -T rag python evaluate_advanced.py > reports/advanced.json.tmp
	mv reports/advanced.json.tmp reports/advanced.json

evaluate-cross:
	@mkdir -p reports
	sh scripts/benchmark-model.sh
	$(COMPOSE) -f compose.yaml -f compose.benchmark.yaml build rag
	$(COMPOSE) -f compose.yaml -f compose.benchmark.yaml run --rm --no-deps -T rag python evaluate_advanced.py --cross > reports/advanced.json.tmp
	mv reports/advanced.json.tmp reports/advanced.json

evaluate-embeddings:
	$(COMPOSE) exec -T -e EMBED_MODEL=all-minilm rag python evaluate.py
	$(COMPOSE) exec -T -e EMBED_MODEL=qwen3-embedding:0.6b rag python evaluate.py

evaluate-report:
	@mkdir -p reports
	@status=0; $(COMPOSE) exec -T rag python evaluate_report.py > reports/latest.json.tmp || status=$$?; \
	python3 -c 'import json; r=json.load(open("reports/latest.json.tmp")); print("Hybrid",r["retrieval"]["hybrid"]["metrics"],"Failures",r["failures"])' && \
	mv reports/latest.json.tmp reports/latest.json && echo "Saved reports/latest.json" || exit 1; exit $$status

evaluate-technical:
	$(COMPOSE) exec -T rag python evaluate_technical.py

evaluate-understanding:
	$(COMPOSE) exec -T rag python evaluate_understanding.py

evaluate-hierarchy:
	python3 rag/evaluate_hierarchy.py --api "http://$$($(COMPOSE) port web 8080)/api"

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
	  'make evaluate-advanced  Compare retrieval stages on the study library' \
	  'make evaluate-cross  Include the optional local CPU cross-encoder' \
	  'make evaluate-embeddings  Compare installed embedding models on fixtures' \
	  'make evaluate-report  Save fixture metrics and baseline changes to reports/latest.json' \
	  'make evaluate-understanding  Check references, code and multipart questions' \
	  'make evaluate-hierarchy  Check list and table retrieval in both modes' \
	  'make evaluate-agent  Check agentic evidence and Java questions' \
	  'make evaluate-technical  Check the running Java study library' \
	  'make evaluate Run native retrieval and answer checks' \
	  'make test     Verify an isolated stack (WITH_OLLAMA=1 for inference)'
