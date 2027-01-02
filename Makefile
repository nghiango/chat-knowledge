COMPOSE ?= docker compose

.PHONY: all run up logs status stop down test evaluate evaluate-technical evaluate-agent evaluate-models evaluate-chunking evaluate-latency evaluate-hierarchy evaluate-understanding evaluate-report evaluate-advanced evaluate-reranking compare-ranking up-semantic evaluate-quality evaluate-markdown evaluate-generation check-semantic compare-study evaluate-study evaluate-semantic evaluate-adaptive evaluate-cross evaluate-embeddings help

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

check-semantic:
	$(COMPOSE) exec -T rag python check_semantic.py

STUDY_SPLIT ?= development
STUDY_MODEL ?= qwen2.5:1.5b
STUDY_REPORT = reports/study-$(subst :,-,$(STUDY_MODEL))-$(STUDY_SPLIT).json

compare-study:
	$(MAKE) evaluate-study STUDY_SPLIT=all STUDY_MODEL=qwen2.5:1.5b
	$(MAKE) evaluate-study STUDY_SPLIT=all STUDY_MODEL=qwen3:4b
	python3 rag/compare_study.py

evaluate-study:
	@mkdir -p reports
	$(COMPOSE) exec -T rag python evaluate_study.py --split "$(STUDY_SPLIT)" --model "$(STUDY_MODEL)" > "$(STUDY_REPORT).tmp"
	python3 rag/study_report.py "$(STUDY_REPORT).tmp" "$(STUDY_REPORT)"
	@echo "Saved $(STUDY_REPORT:.json=.md)"

evaluate-semantic:
	@mkdir -p reports
	$(COMPOSE) exec -T rag python evaluate_semantic.py > reports/semantic.json.tmp
	python3 scripts/semantic-report.py < reports/semantic.json.tmp > reports/semantic-results.md.tmp
	mv reports/semantic.json.tmp reports/semantic.json
	mv reports/semantic-results.md.tmp reports/semantic-results.md

evaluate-adaptive:
	@mkdir -p reports
	$(COMPOSE) exec -T rag python evaluate_adaptive.py > reports/adaptive.json.tmp
	python3 scripts/adaptive-report.py < reports/adaptive.json.tmp > reports/adaptive-results.md.tmp
	mv reports/adaptive.json.tmp reports/adaptive.json
	mv reports/adaptive-results.md.tmp reports/adaptive-results.md

evaluate-generation:
	@mkdir -p reports
	$(COMPOSE) exec -T rag python evaluate_generation.py > reports/generation.json.tmp
	python3 scripts/generation-report.py < reports/generation.json.tmp > reports/generation-results.md.tmp
	mv reports/generation.json.tmp reports/generation.json
	mv reports/generation-results.md.tmp reports/generation-results.md

evaluate-markdown:
	@mkdir -p reports
	$(COMPOSE) exec -T rag python evaluate_markdown.py > reports/markdown.json.tmp
	python3 scripts/markdown-report.py < reports/markdown.json.tmp > reports/markdown-results.md.tmp
	mv reports/markdown.json.tmp reports/markdown.json
	mv reports/markdown-results.md.tmp reports/markdown-results.md

evaluate-quality:
	@mkdir -p reports
	$(COMPOSE) exec -T rag python evaluate_quality.py > reports/quality.json.tmp
	mv reports/quality.json.tmp reports/quality.json

evaluate-reranking:
	@mkdir -p reports
	$(COMPOSE) exec -T -e PASSAGE_RERANK=1 rag python evaluate_advanced.py --only legacy auto > reports/reranking.json.tmp
	mv reports/reranking.json.tmp reports/reranking.json

SEMANTIC_COMPOSE = $(COMPOSE) -f compose.yaml -f compose.benchmark.yaml

up-semantic:
	sh scripts/benchmark-model.sh
	LOCAL_SEMANTIC_RANK=1 $(SEMANTIC_COMPOSE) up --build -d --wait

compare-ranking:
	@mkdir -p reports
	sh scripts/benchmark-model.sh
	$(SEMANTIC_COMPOSE) build rag
	$(SEMANTIC_COMPOSE) run --rm --no-deps -T rag python evaluate_semantic_rank.py baseline >reports/study-baseline.json.tmp
	$(SEMANTIC_COMPOSE) run --rm --no-deps -T rag python evaluate_semantic_rank.py cross >reports/study-cross.json.tmp
	python3 rag/rank_report.py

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

evaluate-chunking:
	@mkdir -p reports
	$(COMPOSE) exec -T rag python evaluate_chunking.py > reports/chunking.json.tmp
	mv reports/chunking.json.tmp reports/chunking.json

evaluate-models:
	@mkdir -p reports
	$(COMPOSE) exec -T rag python evaluate_models.py > reports/models.json.tmp
	mv reports/models.json.tmp reports/models.json

evaluate-latency:
	$(COMPOSE) exec -T rag python evaluate_latency.py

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
	  'make check-semantic  Check the local reviewer against six controlled examples' \
	  'make compare-study      Run both Adaptive answer models and compare matching snapshots' \
	  'make evaluate-study     Evaluate Adaptive on the development bank (STUDY_SPLIT=all includes holdout)' \
	  'make evaluate-semantic  Grade Adaptive answers and claim support with a separate local judge' \
	  'make evaluate-adaptive  Compare full 1.5B and 4B Adaptive answers on Markdown' \
	  'make evaluate-generation  Compare local generation models with fixed Markdown evidence' \
	  'make evaluate-markdown  Check both modes against indexed Markdown notes' \
	  'make evaluate-quality  Grade answers and citations on independent fixtures' \
	  'make compare-ranking   Compare ordinary Adaptive with local MiniLM ranking on Qwen 3 4B' \
	  'make up-semantic       Start the optional local ONNX reranker' \
	  'make evaluate-reranking  Compare v1.16 and v1.17 passage ordering' \
	  'make evaluate-chunking  Compare saved and newly parsed document samples' \
	  'make evaluate-models  Compare local generation and embedding models' \
	  'make evaluate-latency  Measure nine study questions and check citations' \
	  'make evaluate-agent  Check agentic evidence and Java questions' \
	  'make evaluate-technical  Check the running Java study library' \
	  'make evaluate Run native retrieval and answer checks' \
	  'make test     Verify an isolated stack (WITH_OLLAMA=1 for inference)'
