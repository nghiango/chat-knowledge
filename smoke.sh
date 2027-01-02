#!/bin/sh
# Run from the repository root after building the API and installing web dependencies.
set -eu
api='' web='' rag=''
export API_PORT=18087
work=$(mktemp -d)
export DOCUMENTS_DIR="$work/documents" 
cleanup() {
  for pid in "$rag" "$web" "$api"; do
    if [ -n "$pid" ]; then kill "$pid" 2>/dev/null || true; fi
  done
  wait
  rm -rf "$work"
}
trap cleanup EXIT
trap 'exit 1' INT TERM

start_api() {
java -jar api/build/libs/api-1.31.0.jar --server.address=127.0.0.1 --server.port="$API_PORT" &
api=$!
}
start_api
(cd web && exec node node_modules/vite/bin/vite.js) &
web=$!
url=http://127.0.0.1:5173/api/health
check() {
  for attempt in $(seq 1 30); do
    kill -0 "$api" "$web"
    if result=$(curl -s --max-time 6 -w '%{http_code}' "$url") && [ "$result" = "$1" ]; then
      echo "Passed $result"
      return
    fi
    sleep 1
  done
  echo "Unexpected response: $result" >&2
  exit 1
}
check '{"api":"up","python":"down"}503'
rag/.venv/bin/python rag/server.py &
rag=$!
check '{"api":"up","python":"up"}200'
kill -0 "$rag"

docs=http://127.0.0.1:5173/api/documents
test "$(curl -s -o /dev/null -w '%{http_code}' -H 'Origin: https://example.org' "$docs")" = 403
curl -fsS -H 'Origin: http://127.0.0.1:5173' "$docs" >/dev/null
test "$(curl -s -o /dev/null -w '%{http_code}' -H 'Origin: https://example.org' http://127.0.0.1:8011/health)" = 403
echo 'Passed local origin checks'
printf 'Test document\n' > "$work/sample.txt"
touch "$work/empty.txt"
dd if=/dev/zero of="$work/large.txt" bs=1048576 count=11 2>/dev/null
upload() {
  status=$(curl -sS -o "$work/result" -w '%{http_code}' -F "file=@$work/$1;filename=$2" "$docs")
  if [ "$status" != "$3" ]; then
    echo "Expected $3 for $2, got $status" >&2
    exit 1
  fi
  echo "Passed $2 $status"
}
upload sample.txt notes.txt 201
id=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["id"])' "$work/result")
chunks="$docs/$id/chunks"
curl -fsS -X POST "$chunks" > "$work/chunks"
python3 -c 'import json,sys; assert json.load(open(sys.argv[1])) == [{"index":0,"page":None,"text":"Test document"}]' "$work/chunks"
upload sample.txt notes.txt 201
python3 -c 'import json,sys; assert json.load(open(sys.argv[1]))["duplicateOf"]=="notes.txt"' "$work/result"

upload empty.txt empty.txt 400
upload sample.txt unsupported.exe 400
upload sample.txt ../escape.txt 400
upload large.txt large.txt 413

index="$chunks/index"
check_index() {
  curl -fsS "$@" "$index" | python3 -c 'import os,sys,json
model = os.getenv("EMBED_MODEL", "all-minilm")
assert json.load(sys.stdin) == dict(count=1, model=model, dimensions=384 if model=="all-minilm" else 1024)'
}
check_index -X POST
check_index -X POST
kill "$rag"
wait "$rag" || true
rag/.venv/bin/python rag/server.py &
rag=$!
kill "$api"
wait "$api" || true
# Simulate an interrupted worker after the indexing stage was persisted.
printf '{"%s":"indexing"}' "$id" > "$DOCUMENTS_DIR/jobs.json"
start_api
check '{"api":"up","python":"up"}200'
for attempt in $(seq 1 30); do
  curl -fsS http://127.0.0.1:5173/api/jobs > "$work/jobs"
  if grep -q done "$work/jobs"; then break; fi
  sleep 1
done
grep -q done "$work/jobs"
echo "Passed job recovery after restart"
check_index
echo "Passed real embeddings, repeat indexing and service restarts"
curl -fsS "$docs" > "$work/list.json"
python3 - "$work" <<'PY'
import json, sys
from pathlib import Path

work = Path(sys.argv[1])
items = json.loads((work / "list.json").read_text())
assert len(items) == len({item["id"] for item in items}) == 2, items
for item in items:
    assert item["name"] == "notes.txt"
    content = (work / "documents" / item["id"] / "content").read_bytes()
    assert content == (work / "sample.txt").read_bytes()
    assert item["size"] == len(content) and item["uploadedAt"]
print("Passed duplicate names, stored bytes and restart persistence")
PY
curl -fsS "$chunks" | cmp "$work/chunks" -
printf 'Honeybees move pollen between flowers, enabling plants to produce seeds.' > "$work/bees.txt"
upload bees.txt pollination.txt 201
bee=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["id"])' "$work/result")
curl -fsS -X POST "$docs/$bee/chunks" >/dev/null
curl -fsS -X POST "$docs/$bee/chunks/index" >/dev/null
search_status() {
  curl -sS -o "$work/hits" -w '%{http_code}' -H 'Content-Type: application/json' -d "$1" http://127.0.0.1:5173/api/search
}
test "$(search_status '{"query":"  "}')" = 400
test "$(search_status '{"query":"test","topK":21}')" = 400
test "$(search_status '{"query":"How do insects help plants reproduce?","topK":1}')" = 200
python3 - "$work/hits" "$bee" <<'CHECK'
import json, sys
hit, = json.load(open(sys.argv[1]))
assert hit["documentId"] == sys.argv[2] and hit["filename"] == "pollination.txt", hit
assert hit["chunkIndex"] == 0 and "Honeybees" in hit["text"] and hit["page"] is None
print("Passed semantic ranking and source metadata", hit["score"])
CHECK
ask_status() {
  curl -sS -o "$work/answer" -w '%{http_code}' -H 'Content-Type: application/json' -d "$1" http://127.0.0.1:5173/api/ask
}
test "$(ask_status '{"query":""}')" = 400
test "$(ask_status '{"query":"How do honeybees help plants produce seeds?"}')" = 200
python3 - "$work/answer" "$bee" <<'CHECK'
import json, sys
result = json.load(open(sys.argv[1]))
assert result["status"] == "answered" and "pollen" in result["answer"].lower(), result
assert result["sources"][0]["documentId"] == sys.argv[2], result
print("Passed cited answer", result["answer"])
CHECK
test "$(ask_status '{"query":"What is the orbital period of Saturn?"}')" = 200
python3 - "$work/answer" <<'CHECK'
import json, sys
result = json.load(open(sys.argv[1]))
assert result == dict(status="insufficient_evidence", answer=None, sources=[]), result
print("Passed insufficient evidence")
CHECK
test "$(ask_status '{"query":"How many flowers does one honeybee visit per day?"}')" = 200
python3 - "$work/answer" <<'CHECK'
import json, sys
result = json.load(open(sys.argv[1]))
assert result["status"] == "insufficient_evidence", result
print("Passed missing detail in related passage")
CHECK
chats=http://127.0.0.1:5173/api/chats
new_chat() {
  curl -fsS -X POST "$chats" | python3 -c 'import json,sys; print(json.load(sys.stdin)["summary"]["id"])'
}
chat="$chats/$(new_chat)"
other="$chats/$(new_chat)"
send_chat() {
  curl -sS -o "$work/chat" -w '%{http_code}' -H 'Content-Type: application/json' -d "$1" "$chat/messages"
}
test "$(send_chat '{"query":"How do honeybees help plants produce seeds?","expectedTurns":0}')" = 200
test "$(send_chat '{"query":"stale","expectedTurns":0}')" = 409
test "$(send_chat '{"query":"What do they move between flowers?","expectedTurns":1}')" = 200
python3 - "$work/chat" "$bee" <<'CHECK'
import sys,json
chat = json.load(open(sys.argv[1]))
first, follow = chat["turns"]
assert "pollen" in (follow["result"]["answer"] or "").lower(), follow
assert follow["result"]["sources"][0]["documentId"] == sys.argv[2]
print("Passed follow-up", follow["result"]["answer"])
CHECK
curl -fsS -X PUT -H 'Content-Type: application/json' -d '{"title":"Bees"}' "$chat" > "$work/saved"
kill "$api"
wait "$api" || true
start_api
check '{"api":"up","python":"up"}200'
curl -fsS "$chat" | cmp "$work/saved" -
curl -fsS "$other" | python3 -c 'import sys,json; assert json.load(sys.stdin)["turns"] == []'
curl -fsS "$chats" | python3 -c 'import sys,json; assert sorted(i["title"] for i in json.load(sys.stdin)) == ["Bees","New chat"]'
curl -fsS -X DELETE "$other"
test "$(curl -s -o /dev/null -w '%{http_code}' "$other")" = 404
echo "Passed chat restart, isolation, rename, list and deletion"
upload sample.txt fake.pdf 400
printf 'invalid\000text' > "$work/binary.txt"
upload binary.txt binary.txt 400
printf '%%PDF-1.7\ninvalid' > "$work/broken.pdf"
upload broken.pdf malformed.pdf 201
bad=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["id"])' "$work/result")
python3 rag/check_stream.py "$bee" "$bad"
curl -fsS "$docs/$bee/download" | cmp "$work/bees.txt" -
edit_doc() {
  curl -sS -o "$work/edit" -w '%{http_code}' -X PATCH -H 'Content-Type: application/json' -d "$1" "$docs/$bee"
}
test "$(edit_doc '{"name":"../escape.txt"}')" = 400
test "$(edit_doc '{"name":"fake.pdf"}')" = 400
test "$(edit_doc '{"name":"renamed.txt"}')" = 200
test "$(edit_doc '{"collection":"Nature"}')" = 200
test "$(search_status '{"query":"honeybees","collection":"Nature"}')" = 200
python3 -c 'import json,sys; hit,=json.load(open(sys.argv[1])); assert hit["filename"]=="renamed.txt"' "$work/hits"
test "$(search_status '{"query":"honeybees","collection":"Empty"}')" = 200
test "$(cat "$work/hits")" = '[]'
test "$(ask_status '{"query":"How do bees help plants?","collection":"Empty"}')" = 200
grep -q insufficient_evidence "$work/answer"
scope="$chats/$(new_chat)"
curl -fsS -H 'Content-Type: application/json' -d '{"query":"How do bees help plants?","collection":"Empty","expectedTurns":0}' "$scope/messages" | grep -q insufficient_evidence
test "$(curl -s -o /dev/null -w '%{http_code}' -X DELETE "$docs/$bee")" = 204
test "$(curl -s -o /dev/null -w '%{http_code}' "$docs/$bee/download")" = 404
rag/.venv/bin/python - "$bee" "$id" <<'CHECK'
import sys
sys.path.insert(0, "rag")
import vectors
with vectors.connect() as db:
    ids = [r[0] for r in db.execute("SELECT document_id FROM vectors")]
    assert sys.argv[1] not in ids and sys.argv[2] in ids, ids
CHECK
echo "Passed download, duplicate detection, rename, collection isolation and delete"
test "$(curl -s -X POST -o /dev/null -w '%{http_code}' "$docs/$bad/chunks")" = 422
kill "$rag"
wait "$rag" || true
rag=''
test "$(curl -s -o /dev/null -w '%{http_code}' -X DELETE "$docs/$id")" = 503
curl -fsS "$docs/$id/download" | cmp "$work/sample.txt" -
echo "Passed offline deletion rollback"
test "$(send_chat '{"query":"offline","expectedTurns":2}')" = 503
curl -fsS "$chat" | cmp "$work/saved" -
test "$(ask_status '{"query":"test"}')" = 503
test "$(search_status '{"query":"test"}')" = 503
test "$(curl -s -X POST -o /dev/null -w '%{http_code}' "$chunks")" = 503
curl -fsS "$chunks" | cmp "$work/chunks" -
echo "Passed chunk persistence, invalid PDF and offline preview"
