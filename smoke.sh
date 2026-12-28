#!/bin/sh
# Run from the repository root after building the API and installing web dependencies.
set -eu
api='' web='' rag=''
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
java -jar api/build/libs/api-0.8.0.jar --server.address=127.0.0.1 &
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
upload empty.txt empty.txt 400
upload sample.txt unsupported.exe 400
upload sample.txt ../escape.txt 400
upload large.txt large.txt 413

index="$chunks/index"
check_index() {
  curl -fsS "$@" "$index" | python3 -c 'import sys,json; assert json.load(sys.stdin)==dict(count=1,model="all-minilm",dimensions=384)'
}
check_index -X POST
check_index -X POST
kill "$rag"
wait "$rag" || true
rag/.venv/bin/python rag/server.py &
rag=$!
kill "$api"
wait "$api" || true
start_api
check '{"api":"up","python":"up"}200'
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
upload sample.txt malformed.pdf 201
bad=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["id"])' "$work/result")
test "$(curl -s -X POST -o /dev/null -w '%{http_code}' "$docs/$bad/chunks")" = 422
kill "$rag"
wait "$rag" || true
rag=''
test "$(send_chat '{"query":"offline","expectedTurns":2}')" = 503
curl -fsS "$chat" | cmp "$work/saved" -
test "$(ask_status '{"query":"test"}')" = 503
test "$(search_status '{"query":"test"}')" = 503
test "$(curl -s -X POST -o /dev/null -w '%{http_code}' "$chunks")" = 503
curl -fsS "$chunks" | cmp "$work/chunks" -
echo "Passed chunk persistence, invalid PDF and offline preview"
