#!/bin/sh
# Run from the repository root. Use a unique disposable project and data volume.
set -eu
export WEB_PORT="${TEST_PORT:-15173}"
export EMBED_MODEL=all-minilm CHAT_MODEL=qwen2.5:1.5b
tmp=$(mktemp -d)
project="ck-test-$(basename "$tmp" | tr -cd 'a-z0-9' )-$$"
export COMPOSE_PROJECT_NAME="$project"
if [ "${WITH_OLLAMA:-0}" != 1 ]; then
  export OLLAMA_URL=http://127.0.0.1:1
fi
stack() { docker compose -p "$project" "$@"; }
cleanup() {
  if [ "$?" != 0 ]; then stack logs --tail=30 || true; fi
  stack down --volumes --remove-orphans
  rm -rf "$tmp"
}
trap cleanup EXIT
trap 'exit 1' INT TERM
stack up --build --wait --wait-timeout 150
sh scripts/status.sh
url="http://127.0.0.1:$WEB_PORT"
export CHECK_API="$url/api"
curl -fsS "$url/" | grep -q 'Chat Knowledge'
test "$(curl -s -o /dev/null -w '%{http_code}' -H 'Origin: https://example.org' "$CHECK_API/health")" = 403
curl -fsS -H "Origin: $url" "$CHECK_API/documents" >/dev/null
curl -fsS "$CHECK_API/health" | grep -q '"python":"up"'
curl -fsS "$CHECK_API/diagnostics" > "$tmp/models"
cat "$tmp/models"
stack exec -T api curl -fsS http://127.0.0.1:8080/actuator/metrics/jvm.memory.used | grep -q jvm.memory.used
printf 'Honeybees move pollen between flowers, enabling plants to produce seeds.' > "$tmp/bees.txt"
upload() {
  curl -fsS -F "file=@$tmp/bees.txt;filename=$1" "$CHECK_API/documents" > "$tmp/result"
  python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["id"])' "$tmp/result"
}
id=$(upload bees.txt)
doc="$CHECK_API/documents/$id"
curl -fsS -X POST "$doc/chunks" > "$tmp/chunks"
grep -q Honeybees "$tmp/chunks"
if [ "${WITH_OLLAMA:-0}" = 1 ]; then
  grep -Eq '"ready": *true' "$tmp/models"
  curl -fsS -X POST "$doc/chunks/index"
  printf '%%PDF-1.7\ninvalid' > "$tmp/broken.pdf"
  bad=$(curl -fsS -F "file=@$tmp/broken.pdf" "$CHECK_API/documents" | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')
  python3 rag/check_stream.py "$id" "$bad"
else
  grep -Eq '"ready": *false' "$tmp/models"
fi
stack stop
stack run --rm -T --no-deps rag python storage.py backup > "$tmp/backup.zip"
stack run --rm -T --no-deps rag python storage.py restore --root /data/recovered < "$tmp/backup.zip"
stack run --rm -T --no-deps rag python storage.py audit --root /data/recovered
stack run --rm -T --no-deps rag cat "/data/recovered/$id/content" | cmp - "$tmp/bees.txt"
echo "Passed offline backup, restore and audit"
stack down
stack up --wait --wait-timeout 150
curl -fsS "$doc/download" | cmp - "$tmp/bees.txt"
curl -fsS "$doc/chunks" | cmp - "$tmp/chunks"
echo 'Passed proxy, API, metrics and volume persistence across container recreation'
