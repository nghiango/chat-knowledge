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
printf '# Pollination\n\nHoneybees move pollen between flowers, enabling plants to produce seeds.' > "$tmp/bees.md"
export CHECK_SECTION="Pollination"
export CHECK_FOLDER="Science/Insects"
test "$(curl -s -o /dev/null -w '%{http_code}' -F "file=@$tmp/bees.md" --form-string "relativeFolder=../bad" "$CHECK_API/documents")" = 400
upload() {
  curl -fsS -F "file=@$tmp/bees.md;filename=$1" --form-string "collection=Field notes" --form-string "relativeFolder=$CHECK_FOLDER" "$CHECK_API/documents" > "$tmp/result"
  python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["id"])' "$tmp/result"
}
id=$(upload bees.md)
python3 -c 'import json,sys; assert json.load(open(sys.argv[1]))["collection"] == "Field notes"' "$tmp/result"
doc="$CHECK_API/documents/$id"
curl -fsS -X POST "$doc/chunks" > "$tmp/chunks"
grep -q Honeybees "$tmp/chunks"
if [ "${WITH_OLLAMA:-0}" = 1 ]; then
  grep -Eq '"ready": *true' "$tmp/models"
  curl -fsS -X POST "$doc/chunks/index"
  printf '%%PDF-1.7\ninvalid' > "$tmp/broken.pdf"
  bad=$(curl -fsS -F "file=@$tmp/broken.pdf" "$CHECK_API/documents" | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')
  python3 rag/check_stream.py "$id" "$bad"
  cat > "$tmp/queue.md" <<'EOF'
# Queue features
## 1. Enqueue
- **Definition:** Add a message to the queue.
## 2. Dequeue
- **Definition:** Remove the next message from the queue.
## 3. Deduplication
- **Definition:** Detect repeated messages and suppress duplicate processing.
EOF
  queue=$(curl -fsS -F "file=@$tmp/queue.md" --form-string "collection=Queues" "$CHECK_API/documents" |
    python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')
  curl -fsS -X POST "$CHECK_API/documents/$queue/chunks" >/dev/null
  curl -fsS -X POST "$CHECK_API/documents/$queue/chunks/index" >/dev/null
  PYTHONPATH=rag python3 - <<'PYTEST'
import json
from check_stream import request

with request("/chats", method="POST") as response:
    path = "/chats/" + json.load(response)["summary"]["id"] + "/messages"
for i, (query, scope) in enumerate([("Queue features", "Queues"), ("Explain the third one", "Queues"),
                                   ("Explain the third one", "Elsewhere")]):
    with request(path, dict(query=query, collection=scope, expectedTurns=i, mode="agentic")) as response:
        result = json.load(response)["turns"][-1]["result"]
    if i == 0:
        assert "3. Deduplication" in result["answer"], result
    elif i == 1:
        assert result["sources"] and "suppress duplicate processing" in result["answer"], result
    else:
        assert result["status"] == "clarification_needed" and not result["sources"], result
memory = path.removesuffix("/messages") + "/memory"
with request(memory + "?collection=Queues") as response:
    saved = json.load(response)
    assert len(saved) == 2 and saved[0]["items"][2] == "Deduplication", saved
for suffix in ("", "?collection=", "?collection=Elsewhere"):
    with request(memory + suffix) as response:
        assert json.load(response) == []
with request(memory + "?collection=Queues", method="DELETE") as response:
    assert len(json.load(response)["turns"]) == 3
with request(path, dict(query="Explain the third one", collection="Queues", expectedTurns=3)) as response:
    assert json.load(response)["turns"][-1]["result"]["status"] == "clarification_needed"
print("Passed saved follow-up, scope isolation and memory reset")
PYTEST
else
  grep -Eq '"ready": *false' "$tmp/models"
fi
stack stop
stack run --rm -T --no-deps rag python storage.py backup > "$tmp/backup.zip"
stack run --rm -T --no-deps rag python storage.py restore --root /data/recovered < "$tmp/backup.zip"
stack run --rm -T --no-deps rag python storage.py audit --root /data/recovered
stack run --rm -T --no-deps rag cat "/data/recovered/$id/content" | cmp - "$tmp/bees.md"
test "$(stack run --rm -T --no-deps rag cat "/data/recovered/$id/relativeFolder")" = "$CHECK_FOLDER"
echo "Passed offline backup, restore and audit"
stack down
stack up --wait --wait-timeout 150
curl -fsS "$doc/download" | cmp - "$tmp/bees.md"
curl -fsS "$doc/chunks" | cmp - "$tmp/chunks"
echo 'Passed proxy, API, metrics and volume persistence across container recreation'
