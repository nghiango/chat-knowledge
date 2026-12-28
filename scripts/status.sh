#!/bin/sh
set -eu
docker compose ps
docker compose exec -T api sh -ec '
for endpoint in api/health api/diagnostics actuator/metrics/http.server.requests actuator/metrics/jvm.memory.used actuator/metrics/process.uptime; do
  echo "$endpoint"
  curl -fsS "http://127.0.0.1:8080/$endpoint"
  echo
done'
