COMPOSE ?= docker compose

.PHONY: all run up logs status stop down test help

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

help:
	@printf '%s\n' \
	  'make          Build and start React, Spring and Python in Docker' \
	  'make logs     Follow service logs' \
	  'make status   Show service health and ports' \
	  'make stop     Stop services' \
	  'make down     Remove containers and keep library data' \
	  'make test     Verify an isolated stack (WITH_OLLAMA=1 for inference)'
