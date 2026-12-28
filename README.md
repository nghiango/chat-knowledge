# Chat Knowledge

## v0.11 · Streaming and background work

Restart the three services with the usual commands below. No new models or packages
are required. Each embedding database builds a persistent SQLite FTS5 keyword index
on first access. That first open can take longer and requires additional disk space.
Index replacement and deletion update the associated keyword rows transactionally.

### Chat

The composer shows progress and provisional text from local Ollama. Drafts have
not passed evidence checks. Only a final answer with matching evidence or an
insufficient-evidence result is saved. **Stop** cancels an active stream and keeps
the question available for editing. Cancellation cannot undo a completed turn.
Backend inference may continue briefly until the next write detects the closed stream.
The single-question Search view and the original non-streaming endpoints still work.

| Endpoint | Behavior |
| --- | --- |
| POST /api/chats/{id}/messages/stream | Same body as messages. Returns newline-delimited JSON events for retrieving, generating, draft, complete or error |
| DELETE /api/chats/{id}/generation | Stop the active stream for that chat. Returns 204 or 404 if already inactive |
| POST /api/jobs | Submit a JSON array of 1–100 document UUIDs. Returns 202 or 409 if another batch is running |
| GET /api/jobs | Read the latest batch as a document ID to stage mapping |

Each draft contains the full provisional text so far. A complete event contains
the saved chat. If the connection drops, refresh chats to check the last saved turn.

### Background batches

Select files in Documents and choose **Process & index**. Spring runs one batch
at a time, sequentially, even if the tab closes. The UI polls every second during
a batch and shows queued, processing, indexing, done or failed per file. A failure
does not block other files. The progress bar counts finished files, including failures.
Jobs and status are held in Spring memory. Restarting Spring clears the queue.
Completed chunks and indexes remain on disk. Check status before resubmitting
interrupted files. Individual processing and reindex controls remain synchronous.

### Retrieval timing

Python keeps up to 128 recent query strings and embeddings in process memory.
Restart Python to clear them. Searches still check document revisions and scope
and rank current passages on each request. Run `rag/.venv/bin/python rag/evaluate.py`
to compare retrieval with empty and warm query caches. This measures retrieval,
excluding chat generation and browser or Spring overhead.

## v0.10 · Document management

Existing documents start **Unfiled**. No migration is needed. Spring and Python
must point to the same DOCUMENTS_DIR. Use **Documents** to filter filenames,
sort by newest, name or size, and download the original file. Uploading identical
bytes shows a duplicate notice and preserves both copies with separate IDs.

- **Rename** keeps the extension and document ID. **Move** assigns one case-sensitive
  collection name (up to 80 characters). Enter a new name to create a collection or
  clear the field to unfile. Empty collections disappear from the library.
- Use **Select visible** or individual checkboxes, then **Process & index**.
  Spring processes missing chunks and indexes each selected document in sequence
  using the active model. The browser reconnects to the batch on reload.
- Choose a collection in chat or Search to restrict retrieval before ranking.
  Each chat turn records its scope. Reopening a chat restores its latest scope.
  Only recent turns with matching scope are included for follow-ups. Collections
  organize the shared library and do not provide access control.
- **Delete** permanently removes the file, chunks and both models' vector rows after
  confirmation. If Python is offline the API restores the document and returns 503.
  Saved chat excerpts remain readable, including earlier filenames. To remove those
  excerpts, delete the corresponding chats separately.

| Endpoint | Behavior |
| --- | --- |
| PATCH /api/documents/{id} | Send either `{"name":"notes.md"}` or `{"collection":"Research"}` |
| GET /api/documents/{id}/download | Original bytes as an attachment |
| DELETE /api/documents/{id} | Remove the document and indexes, returning 204 |

Search, Ask and chat message requests accept an optional `collection` field.
Omit it or use null for all documents, an empty string for Unfiled, or the exact
name for one collection. No reindex is required after a rename or move.

## v0.9 · Hybrid retrieval

Existing MiniLM indexes work immediately. Search, Ask and chat combine cosine
similarity with SQLite FTS5 keyword ranking. Use a Python build supporting FTS5
and SQLite extension loading. No extra Python packages are needed.

- The hybrid rank adds 0.20 divided by the one-based BM25 rank to the cosine
  score for keyword hits. Exact matches for all mixed letter-and-digit identifiers
  (such as INC-4821) take priority. The API's score remains raw cosine similarity.
- Text duplicates after Unicode normalization, case folding and whitespace
  normalization share one result. The highest-ranked copy supplies the citation.
- The service scans current vectors and ranks an in-memory candidate list using
  the persistent keyword index. This favors small local collections.
- New chunks prefer paragraph, line, sentence and word endings within the last
  200 characters of a 1,000-character window. To apply this to existing files,
  choose **Reprocess** in Documents, then **Index chunks** if the revision changed.
  Reprocessing replaces saved chunks. Stale vectors are excluded until reindexed.

### Optional multilingual retrieval

The default is all-minilm. To switch, stop only the Python service and run these
commands from the repository root with Ollama running.

```sh
ollama pull qwen3-embedding:0.6b
EMBED_MODEL=qwen3-embedding:0.6b rag/.venv/bin/python rag/server.py
```

Index each processed file once for this model. Its 1,024-dimensional vectors use
a separate vectors-qwen3.sqlite3 database. Restart Python without EMBED_MODEL to
return to MiniLM. Changing models does not change document chunks or history.
The generator stays on Qwen 2.5. Follow-up detection still uses English cues.

### Reproduce the retrieval comparison

```sh
rag/.venv/bin/python rag/evaluate.py
EMBED_MODEL=qwen3-embedding:0.6b rag/.venv/bin/python rag/evaluate.py
```

The script creates eight temporary documents and checks ten labeled queries.
Both models ranked the expected document first on 8/10 with cosine and 10/10
with hybrid ranking. Mean reciprocal rank rose from 0.90 to 1.00. Both improvements
were incident-ID questions. This small fixture checks ranking behavior and does
not measure general answer quality or establish a multilingual advantage.

## v0.8 · Chat workspace

Run `cd web && npm ci` to install the new UI dependencies. Start the existing
services as described under **Run locally**. No data migration or new model is required.

- **New chat** opens the conversation composer. Collapse the sidebar for more space.
  On screens up to 760 px wide, use the menu button to open the drawer and Escape to close it.
- **Search** offers ranked passages and single questions outside saved chats.
- **Documents** handles uploads, processing, indexing and previews. Select a citation
  in a reply, then its filename to jump to the corresponding library entry.
- The moon or sun toggles the theme. The initial theme follows the browser preference.
  Changes persist in local storage. Click the sidebar service indicator to check Spring and Python.
- Answers support Markdown lists, emphasis, code and tables. Raw HTML and embedded images
  are disabled. Generated links appear as text. Source previews show the original plain text.

## v0.7 · Saved conversations

Use the same models and services as v0.6. No migration is required. Type a question
in the chat panel and press Enter to send. Shift+Enter inserts a line break.
Select a numbered reference to preview the passage saved with the answer.
Select the filename to jump to the library. Use **New chat** for another topic,
or reopen, rename or delete a conversation from the chat panel. Deleting a chat
permanently removes its transcript and leaves documents and indexes intact.

Spring stores plain JSON under `DOCUMENTS_DIR/chats/` (default
`~/.chat-knowledge/documents/chats/`). These files include questions, replies and
cited text. Keep this single-user app local. Saved sources are snapshots and can
differ from the current index. All conversations share the same document library.

English follow-up cues such as “they” and “what about” use up to three recent
turns (350 characters per question and per answer) to clarify the query. This heuristic
can miss references. Each reply still requires fresh evidence from the index.

| Spring endpoint | Action |
| --- | --- |
| GET /api/chats | List summaries, most recently changed first |
| POST /api/chats | Create an empty conversation |
| GET /api/chats/{id} | Load summary and turns |
| PUT /api/chats/{id} | Rename with `{"title":"Bees"}` |
| DELETE /api/chats/{id} | Delete the conversation |
| POST /api/chats/{id}/messages | Send `{"query":"What do they move?","expectedTurns":1}` |

Use the current number of completed turns for expectedTurns, starting at zero.
A 409 means the chat changed. Refresh before retrying. Failed inference leaves
the transcript unchanged. **Search** opens the earlier
stateless tools.

## v0.6 · Ask your documents

Start Ollama and install both local models once.

```sh
ollama pull all-minilm
ollama pull qwen2.5:1.5b
```

Follow **Run locally** below. Upload, process and index a document, or reuse an
existing index. Enter a question and select **Ask** for a single answer with
supporting passages. **Search** still works without the generation model.
This single-question endpoint keeps no conversation history.

```sh
curl -sS http://127.0.0.1:8080/api/ask \
  -H 'Content-Type: application/json' \
  -d '{"query":"How do honeybees help plants produce seeds?","topK":5}'
```

The request uses the search contract below. Ask considers at most five passages
with cosine scores of at least 0.30 or exact identifier matches. This starting threshold can miss relevant
text. Python sends only the question and selected passage text to local Qwen.
It matches supporting quotes to the retrieved text after normalizing whitespace
and resolves source metadata from the index.

- HTTP 200 with `status: answered` includes an answer string and a sources array
  with the same fields as search results.
- HTTP 200 with `status: insufficient_evidence` includes a null answer and empty
  sources when no passages qualify, the model abstains or quotes cannot be matched.
- Invalid queries return 400. An unavailable model or backend returns 503.

Quote matching checks that the text exists. It cannot prove the generated
interpretation is correct. Check the supporting passages before relying on an answer.

## v0.5 · Semantic search

Start the services using the instructions below. Spring and Python must use the same
document directory. Existing v0.4 indexes work without migration. For new files,
upload, process and index them first. Enter a topic or question in **Ask your documents**, choose a result limit and select **Search**. Select a filename to jump
to its library entry. The UI displays chunk numbers starting at 1.

Try the API with Spring, Python and Ollama running.

```sh
curl -sS http://127.0.0.1:8080/api/search \
  -H 'Content-Type: application/json' \
  -d '{"query":"How do insects help plants reproduce?","topK":5}'
```

The JSON array contains `documentId`, `filename`, zero-based `chunkIndex`, `page`
(null for plain text and Markdown), `text` and `score`. Hybrid ranking determines result order.
Scores are cosine similarities, not probabilities. There is no minimum
score, so unrelated passages can appear. Search returns excerpts without generating answers.

The query must contain 1–2,000 characters after trimming. The optional integer
`topK` defaults to 5 and accepts 1–20. Invalid parameters return 400, oversized
requests above 32 KiB return 413 and unavailable search dependencies return 503.
An empty library returns an empty array.

Python embeds the query with the same local model used for indexing and checks
chunk-file hashes before ranking. Missing sources and outdated revisions are
excluded. Reindex changed chunks. Reading hashes and scanning vectors on each
request is intended for small local libraries.

## v0.4 · Local vector indexing

Start Ollama locally (desktop app or `ollama serve`). Run `ollama pull all-minilm`
once. Follow **Run locally** below, including the updated Python requirements.
Use a Python build with SQLite extension loading enabled. If overriding
`DOCUMENTS_DIR`, export the same absolute path for Python and Spring.

1. Upload a document and select **Process document**, or use an existing processed file.
2. Select **Index chunks**. Python sends the text to local Ollama on port 11434.
3. Check the indexed count. **Reindex** replaces that document's vectors in one transaction.

Spring exposes GET (status) and POST (index) at
`/api/documents/{id}/chunks/index`. Both return count, model and dimensions.
A missing document or chunks file returns 404. Indexing failures return 503.
Ollama generates both document and query embeddings.

By default Python stores one 384-dimensional cosine vector per chunk in the sqlite-vec
table `vectors` in `~/.chat-knowledge/documents/vectors.sqlite3`, including text,
page, document ID, chunk index, model and chunk-file SHA-256. Status only counts
the current revision. Reindex after changing chunks to replace stale rows.
The encoder pools non-overlapping 200-character windows by summing and normalizing
their vectors. This is an initial English-oriented model and chunking strategy.

Individual indexing is synchronous. Spring times out after five minutes and Python may
finish later. Reload to confirm status before retrying. Keep the local database
private since it includes document text. Search uses the same local model.

## v0.3 · Document parsing and chunk preview

After starting the services below, choose **Process document** on an existing or
new upload. Use **Previous** and **Next** to inspect extracted chunks. **View chunks**
reopens saved results even when Python is offline.

Spring sends the original bytes to Python on demand. Python reads UTF-8 TXT and
Markdown (markup preserved) or extracts selectable PDF text using pypdf.
Each chunk contains up to 1,000 Unicode characters with 150 characters of overlap
within each page. PDF page numbers start at 1. Blank pages are skipped.
OCR is not yet available.

- POST `/api/documents/{id}/chunks` generates or replaces `chunks.json` alongside the original after successful parsing.
- GET `/api/documents/{id}/chunks` returns the saved array of `index` (zero-based), `page` (null for text) and `text`. Missing results return 404.
- The document list includes a `processed` flag. A failed retry preserves previous results.
- Unreadable, encrypted or empty documents and outputs exceeding 15,000 chunks return 422. Python connection failures or a 30-second timeout return 503.

Use trusted documents only. Processing runs synchronously and the preview loads
the entire chunk array into memory. Large PDFs can be resource intensive.

## v0.2 · Document library

See the [implementation checklist](PROGRESS.md) for progress and verification.

Start the three services below, open the web app, choose a file and click **Upload**.
The library shows the filename, size and upload time. **Refresh library** reloads the list.
Uploads work while Python is offline. Files remain on disk after restarting Spring.

| API | Result |
| --- | --- |
| POST `/api/documents` with multipart field `file` | 201 with `id`, `name`, `size` in bytes and `uploadedAt` |
| GET `/api/documents` | 200 with a JSON array, newest first |

For example, from the project root with Spring running, this saves a copy of the README.

```sh
curl -F file=@README.md http://127.0.0.1:8080/api/documents
curl http://127.0.0.1:8080/api/documents
```

Spring stores each upload under `~/.chat-knowledge/documents/<uuid>/` as
`content` and `name`. Set `DOCUMENTS_DIR` to an absolute directory before starting
Spring to change the location. Duplicate names create separate records. The upload
time comes from the stored content's modification time.

This local, single-user prototype has no authentication. Use trusted files only.
Validation checks the extension (.txt, .md, .pdf), filename and size (1 byte to 10 MiB).
Invalid uploads return 400 and oversized uploads return 413. Content extraction is a separate step.

## v0.1 · Connectivity

The first version verifies the connection between three local components.

1. Initialize React with Vite in `web/`, Spring Boot with Gradle in `api/`, and a Python HTTP service in `rag/`.
2. Route browser requests through Vite to Spring. Spring owns the public API and calls Python over HTTP.
3. Verify the healthy and unavailable states. A user can restart Python and click **Check again** without restarting Spring or reloading the page.

Future versions can add document ingestion, embeddings, vector storage, retrieval and model-generated answers. This version requires no database, model or API keys.

## Run locally

Use JDK 21 or 26, Node.js 22.12+ and Python 3.10+. The Gradle wrapper is included.
Run each command in a separate terminal from the repository root.

```sh
python3 -m venv rag/.venv
rag/.venv/bin/python -m pip install -r rag/requirements.txt
rag/.venv/bin/python rag/server.py
```

```sh
cd api && ./gradlew bootRun
```

```sh
cd web && npm ci && npm run dev
```

Open [Chat Knowledge](http://127.0.0.1:5173). Both services should show **Connected**.
Stop each process with Ctrl+C.

| Request | Expected result |
| --- | --- |
| Python GET `http://127.0.0.1:8011/health` | 200 `{"status":"up"}` |
| Spring GET `http://127.0.0.1:8080/api/health` | 200 `{"api":"up","python":"up"}` |
| Vite GET `http://127.0.0.1:5173/api/health` | Same response as Spring |

Spring accepts a different Python base URL via `RAG_URL`. When Python is unavailable, Spring returns 503 with `{"api":"up","python":"down"}`. When Spring is unreachable, the UI shows Python as **Unknown**.

## Verify v0.11

With both models installed, Ollama running and all three project services stopped and the default ports free, run from the repository root.

```sh
(cd rag && .venv/bin/python -m unittest)
(cd web && npm ci && npm run build)
(cd api && ./gradlew test bootJar)
sh smoke.sh
```

The smoke test starts Vite and Spring, checks the 503 response through the proxy, starts Python, checks for 200 and tests document uploads through the proxy. It indexes sample text twice and restarts Spring and Python to verify persistence, checks semantic search, a cited answer and an unsupported question, then stops its processes and removes its temporary storage.
