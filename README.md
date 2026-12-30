# Chat Knowledge

## v1.13.0 · Docker Desktop quick start

Chat Knowledge is a single-user local RAG workspace. See the [release notes](RELEASE_NOTES.md)
for upgrade, recovery and validation details. Keep services on loopback.

From the repository root, start Docker Desktop and host Ollama. Install the models
once if needed with `ollama pull all-minilm` and `ollama pull qwen2.5:1.5b`.
The host provides local inference so Docker can reuse existing models.

```sh
make
```

`make`, `make run` and `make up` build and start Python, Spring and React in
the background, wait for all three health checks and print the local URL.
Open [Chat Knowledge](http://127.0.0.1:5173) or choose another port with
`make WEB_PORT=5174`. Ollama runs separately on the host.

Use `make status` to check service health, `make logs` to follow logs and
`make stop` to stop the stack. `make down` also removes the containers and
preserves the library volume. Run `make test` for an isolated Compose check
or `make test WITH_OLLAMA=1` to include inference.

Without Make, run `docker compose up --build -d --wait`. The first build
downloads dependencies and runs Spring and Python tests. Only Nginx
publishes a host port, bound to loopback.

The native workflow below still works. Replace port 8080 in the native API examples
with the Nginx port when using Compose.

```text
Browser → Nginx (React + /api proxy) → Spring → Python → host Ollama
                                         ↘       ↙
                                       knowledge volume
```

Nginx forwards /api traffic without response buffering. Spring and Python share
/data/documents in the named knowledge volume. Both run as UID 10001. Compose uses
a separate library from the native ~/.chat-knowledge directory. Existing native
documents and chats are left untouched. Do not run two writers against the same SQLite files.

### Advanced retrieval in v1.10

Start with `make`. Existing indexes gain a SQLite glossary automatically when
opened. No document reprocessing, embedding change or external API is required.
Search for `JMM visibility` and open **Why this ranked** to inspect the alternative
phrase, source chunk, fusion contribution and document bonus when available.

The default `RETRIEVAL_STAGES=auto` selects the combined stages for short topic
queries with two to eight significant terms. It bypasses standalone definitions,
common question prefixes, exact mixed identifiers and multiline history. Agentic
uses the stages only on the first retrieval so later planner searches remain
independent. A retrieval attempt can include one additional embedding and rank
list. Each fused pass counts as one logical search.

For a controlled comparison, set `RETRIEVAL_STAGES=` in `.env` for the v1.9 ranking
path or choose a comma-separated subset of the following stages. Run `make` again
after changing the setting.

| Stage | Behavior |
|---|---|
| `multi` | Fuse the original hybrid ranking with one glossary expansion or shortened question. Reciprocal rank weights are 1 and 0.7 with offset 10. |
| `documents` | Add 12% of the total from each document’s three strongest candidate scores. |
| `dedup` | Keep the earlier passage for pairs with embedding cosine at least 0.965 and word-set similarity at least 0.8, subject to checks for quantities, inline code and negation. |

Glossary discovery looks for explicit acronym and initial-letter pairs in indexed
text. Each entry records its document, revision and chunk. The current collection
and revision filter apply before resolving an acronym. Ambiguous expansions are
skipped. Reindexing replaces glossary entries and deleting a document removes
them. Initials and occurrence counts are heuristics. Verify the linked passage
when an expansion looks unexpected.

For model generation, short excerpts keep their space and longer passages share
the remaining budget of approximately 4,200 evidence tokens. This estimate uses
the local parser and excludes model instructions, question, metadata and history.
Direct extracts do not use this generation budget.

#### Comparing retrieval options

| Command | What it measures |
|---|---|
| `make evaluate-advanced` | Compare baseline, auto, individual stages and their combination on 36 study questions. |
| `make evaluate-cross` | Run the same comparison with an additional CPU MiniLM cross-encoder pass. |
| `make evaluate-embeddings` | Compare the two supported Ollama embedding models on temporary fixture indexes. Both models must already be installed. |

The first two commands write `reports/advanced.json`. They use the active study
index and check for expected phrases in a single passage among the first ten.
They do not generate answers, save chats or measure complete factual accuracy.
The cross-encoder command builds a separate benchmark image and downloads
checksum-verified files for the quantized
[MiniLM cross-encoder](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L-6-v2)
to `.models/miniLM` on first use. Inference runs locally. This benchmark does
not change the app’s optional reranking endpoint.

### Retrieval diagnostics in v1.9

Expand **Retrieval confidence** under a new chat turn or an Ask result. The panel
shows the question terms found in evidence, missing terms and subquestions,
heading matches, repeated terms across documents, and each search phrase with
its candidate and selection counts. Older saved turns have no trace. Chat traces
are saved locally with the turn. The first line of each search phrase is limited
to 240 characters. It may include resolved topics from conversation history.

API clients can send `"diagnostics": true` to `POST /api/ask`. Chat requests
enable diagnostics automatically. The summary uses final cited passages on success
and selected passages on abstention. Attempt coverage uses the original question
and newly selected passages. Follow-ups and synonyms can therefore have low word
overlap even when a retrieval is useful. Repeated terms do not prove agreement.

| Level | Retrieval signal |
|---|---|
| Low | No selected evidence, an uncovered question part, or weak overlap and cosine |
| Medium | At least 50% term coverage or cosine at least 0.4, below the high tier |
| High | Definition, glossary, exact identifier or outline match, or at least 80% term coverage with cosine at least 0.5 |

Missing parts take precedence. These levels estimate retrieval relevance only.
The agent can refine an incomplete search when its planner provides no new phrase.
Existing evidence checks and search limits still apply. Outcome labels describe
where processing stopped. A missing result alone cannot diagnose a parsing or
indexing failure.

**Why this ranked** in Search shows contributions to the hybrid score before
optional reranking. Exact identifiers and extracted definitions have separate
priority. A promoted section shows its heading match instead of a blended score.

#### Repeatable regression report

Run `make evaluate-report` with Docker and Ollama running. It writes
`reports/latest.json` using a temporary 16-document index and fixed evidence
fixtures. It does not search your personal documents or save test chats.
The command fails if a measured hybrid metric falls below the all-minilm
v1.8 baseline or a fixed answer check fails. Other embedding models report raw
metrics without that baseline gate.

| Method | Top 1 | Recall@5 | Recall@10 | MRR |
|---|---:|---:|---:|---:|
| v1.8 cosine | 90% | 100% | 100% | 0.950 |
| v1.8 hybrid | 95% | 100% | 100% | 0.975 |

Each of 20 questions has one target document. Recall is the fraction with that
target in the first K results. MRR averages reciprocal ranks with zero for misses.
For each answer mode, two supported questions check the expected phrase and
source, and two unsupported questions check abstention. These are narrow proxies
for relevance, citation correctness and support. The fixture scores cannot
establish general faithfulness or correctness of all generated claims.

### Query understanding in v1.8

In a chat, ask “Redis use cases” and then “Explain the third one”. Both modes
resolve positions in top-level lists and simple tables. They search the selected
collection again before answering. Try “What is PECS?” followed by “Give me a
Java example”. A complete matching example can be quoted from a freshly retrieved
passage. If a reference is missing or follows a two-topic comparison, a reply
can ask for clarification. Restate the question with the topic you mean.

Agentic mode supports “Redis vs Kafka” and two or three independent questions,
such as “What is JMM? What is PECS?”. It reserves evidence for each part within
the active search budget. Use explicit question boundaries. Implicit
dependencies can be missed. Classic retains its single search.

Both modes can expand technical shorthand such as “JMM visibility”. On less
structured questions the Agentic planner can classify intent and propose a
technical search. Term overlap guides retries and helps check multi-part
coverage. It is a heuristic, not a calibrated probability. The same local model
reviews generated answers, so inspect citations for important details.
No language translation service or new model is needed.

Run `make evaluate-understanding` with the matching study library to exercise
follow-ups, a verbatim code example, shorthand, comparisons and multi-part
retrieval. The checks pass history directly to Python without saving chats.
`make test WITH_OLLAMA=1` exercises saved turns and collection boundaries in an
isolated test project.

### Hierarchical retrieval in v1.7

Ask “Redis use cases”, “What are the Redis eviction policies?” or “What are the
Spring transaction propagation types?” in either mode. The service builds a heading
map at Markdown indexing time. Existing documents populate the cache on first use.
A process restart clears the cache. Each search still verifies chunk hashes and
collection membership. The cache holds up to 128 maps representing up to 16 MiB
of chunk JSON. This is a source-size budget, not a cap on Python memory.
No reindex or migration is needed. It can match a topic in a parent heading,
collect sibling titles, and return Markdown lists or tables across chunk boundaries.
Source previews contain selected lines. The chunk range spans their original locations.

A matching numbered outline takes priority over a summary table. Otherwise
eligible lists and tables in the introductory section are paged in source order.
When a response shows a page count, repeat the original standalone question with
`page 2` appended, for example `Queue features page 2`. Replace an existing page number
when moving forward. Pages use the same scope and query. A changed index can change
the results. A nonexistent page can return insufficient evidence.

English list requests support selected Spanish, French and Vietnamese equivalents
for use cases, types, features, advantages, strategies and eviction policies. Try
`¿Cuáles son los casos de uso de Redis?`, `Quels sont les cas d’utilisation de Redis ?`
or `Liệt kê các trường hợp sử dụng của Redis`. Extracted material keeps its source
language. More specific questions
use normal retrieval, which can include a short parent introduction or reconstruct
a table with its header. For broad list queries the planner can use nearby section
names to refine a search. Agentic “why” and “how” questions keep focused excerpts
to avoid introducing unrelated sections into explanations.
The agent considers up to 18 initial candidates for broad lists and 12 for ordinary
questions with default settings.

Pages normally contain up to 40 complete items or 4,800 characters, including
repeated table headers. Indented continuations and nested items stay with their
parent. Tables may omit outer pipes. A single long item with its header can use
up to 12,000 characters. Larger units, linked lists, HTML tables, multiline cells
and unusual Markdown can require ordinary retrieval or a more specific question.

Run `make evaluate-hierarchy` with the matching study library to check both modes
through the API. It checks phrases, citation ranges and extracted lines in order
without saving chats. It cannot establish that the original source is correct or
that retrieval found every relevant passage.

### Readable answers in v1.5

Classic and Agentic share English question patterns and Markdown writing rules.
Ask “Compare ArrayList and LinkedList” for a short comparison, “Compare ArrayList
and LinkedList in a table” for a table, or “Explain PECS in detail with a Java
code example” for a longer explanation. Include “briefly” for a short answer.
These instructions guide local generation. Actual length and formatting vary with
the model and evidence. There is no new preference to configure.

Direct comparisons keep the source wording and emphasize labels. Generated
responses use question-specific prompts for definitions, choices, causes,
procedures, comparisons, architecture and troubleshooting. Final answer cleanup
removes obvious repeated prose and trailing example lead-ins. Unclosed code
fences fail validation. Drafts can look different while streaming.

On the multi-step path, the agent checks readability during evidence review.
If time permits, it can try one more draft using the same retrieved evidence.
The previous supported answer remains available if that attempt fails verification.
Direct extracts and the single-pass definition path skip model review.

### Agentic chat

The chat composer defaults to **Agentic**. Switch to **Classic** for the previous
single-search workflow. This preference is stored in the browser and applies
to Ask on the Search page. Regular passage searches are unchanged.

The agent searches only the selected collection. It can answer direct questions
from matched source sentences, compare two terms with separate searches, or
ask the local chat model for a more focused query. For harder questions it
combines excerpts, drafts an answer and asks the same model to check whether
the cited evidence supports the answer and covers the question. The reviewer
can request another search. The service checks passage references and numbers
before returning a synthesized answer. A model can still approve a mistake,
especially with ambiguous terminology. Review the cited passages.

### Claim evidence in v1.13

In Agentic chat or Search → Ask, expand **Evidence by claim**. Each entry
links to the supporting passages in that answer. A **Partial answer** notice
lists unanswered independent questions or counts omitted statements. Try
“What is JMM? What is NonexistentConceptZXQ?” against Java notes.

Direct excerpts use the existing source checks. Generated prose is split at
sentence and line boundaries. Bullets, tables, inline-code lines and fenced
blocks are checked as units to preserve their formatting. Exact matches use
the cited text. The local model reviews paraphrases against cited evidence,
with up to eight additional review calls per draft. A single generated unit
uses the existing answer review. Citation indices and numeric values must
match the selected evidence. If no claim survives, the agent can retry
within its search budget or return insufficient evidence. Comparisons still
require both sides. Classic retains its existing verification behavior.

The API keeps `status: answered` for useful partial results. Check
`verification.partial`, `verification.removed` and `verification.missing`.
Each entry in `verification.claims` has text, a method (extract or review)
and one-based citation positions in the final sources array. Saved chats
from earlier releases may lack this field.

Reviews can add latency, reject valid paraphrases or miss unsupported details
within compound statements. A matching quote can also be misleading outside
its context. Inspect the source before relying on a claim.

### Adaptive search in v1.12

In Agentic chat, choose **Auto** or **Max 1** through **Max 6**. The selection
applies to subsequent messages until changed or the page reloads. Ask on the
Search page uses Auto. Set `AGENT_MAX_SEARCHES` in `.env` to cap all agentic
requests at 1–6 searches (default 6), then run `make`. A search counts one
retrieval pass, which may internally combine rankings. Model calls are separate.

| Auto strategy | Maximum passes |
| --- | ---: |
| Short definition | 2 |
| Focused question or section overview | 3 |
| Comparison or complex explanation | 4 |
| Two or three explicit questions | One per question plus one retry |

A matching definition can finish in one pass. Comparisons look for missing
definitions in the current scope. Multiple questions share a pool of evidence.
The agent can reserve a passage from a follow-up search for the next draft.
Expand **Retrieval confidence** to inspect the strategy, effective limit, search
purposes, new passage counts and stopping reason. A low cap can leave part of
a question unanswered. More searches can take longer and cannot guarantee accuracy.

Repeated searches or missing evidence
can end the loop early. Agentic turns stream progress updates and show the
search count after completion. Only a final result is saved. This mode can
take longer because it can make multiple calls to Ollama. It uses your existing
models and indexes. No external browsing or command execution is available to
the agent. Existing optional reranker settings still apply.

API clients can send `"mode":"agentic"` or `"mode":"classic"` to
`POST /api/ask` or either chat message endpoint. Omitted mode uses Classic
for compatibility. Optionally include `"searchBudget":4` in an agentic request
to override Auto within the server cap. Agentic results add `mode` and `searches`.
With diagnostics enabled, `diagnostics.plan` records the strategy and outcome
for turns that reach retrieval. Streaming emits `agent` events with `stage`,
`searches`, `strategy` and `budget` before the final chat.

Run `make evaluate-agent` against a running Compose Java study library to test
two supported and two unsupported fixture questions, the 13 existing study checks,
and four comparison or mechanism questions. The fixtures use local inference.
The checks look for expected phrases and citations, and cannot measure full
factual accuracy. They do not create saved chats.

### v1.3 Markdown sections and citations

New Markdown imports track the heading hierarchy and use it when embedding
and keyword-indexing each chunk. A short question and answer can stay together.
Headings beginning with one to six hashes, fenced code, and explicit Q: or
Question: labels are recognized. This parser handles common Markdown patterns.
Setext headings and more complex nested markup may not be recognized.

New search results and chat citations show the section path when available.
For longer questions, retrieval can include up to 400 characters from one
neighboring chunk on either side within the chosen section. A chunk range in
the citation indicates that expansion. The cosine score belongs to the original
matching chunk. Comparisons can cite two adjacent conditional rules verbatim
when their labels match the question.

Existing Markdown indexes work immediately. The app reconstructs section
labels and adjacent context from the stored text during retrieval. Old saved
chats keep their original citations. New chunk boundaries and heading-aware
embeddings apply on import or explicit reprocessing and indexing. There is
no automatic bulk rewrite of your original files, chunks or vectors.

### Retrieval and answer checks

Choose **Search** to see round-trip time, unique document count and highest
cosine similarity for the current results. Timing includes the browser request.
Cosine similarity measures vector proximity and does not establish answer accuracy.

Expand **Why this ranked** on a result to see its semantic and keyword ranks,
navigation penalty and evidence eligibility. API clients can request these
fields with `"diagnostics": true` in a search request. Eligibility describes the
passage before answer generation. Only the first five results are considered
by Classic Ask, and a qualifying passage need not appear in the final citations.

Hybrid search adds up to 0.15 for shared adjacent Japanese or Chinese characters.
It collapses contained passages when the shorter one has at least 100 normalized
characters, covers at least 90% of the longer one and has matching digit sequences.
The higher-ranked passage wins, so a short extra prefix or suffix can be lost.

For optional cross-encoder reranking, set `RERANK_URL` to a trusted local
Jina-compatible rerank endpoint reachable by Python and set `RERANK_MODEL`
to its served model. Restart with `make`. No reranker is installed or enabled
by default. The endpoint receives the query (including any follow-up context)
and up to 20 passages. It must return a results array with one zero-based
index and numeric relevance_score per passage. A timeout or invalid response
keeps hybrid order. Exact identifier matches retain priority.

Run `make evaluate-technical` against a running Compose library containing
Java study material. It checks 11 fixed questions for expected words and
phrases in retrieval results and cited answers, plus two explanation questions
that require section citations and matching concepts. The command exits nonzero for
missing markers and saves no chat history. For a specific collection use
`docker compose exec -T rag python evaluate_technical.py --collection docs`.
These checks depend on your library and cannot establish factual accuracy.

With the native Python environment installed and Ollama running, use
`make evaluate` or `make evaluate EMBED_MODEL=qwen3-embedding:0.6b`.
These commands run retrieval against temporary data and check four chat
responses against a fixed library passage. Two questions require abstention.
The answer validator rejects numeric tokens absent from cited passages.
It can reject equivalent formats and cannot verify that a number refers
to the right fact. Always review the cited text.

### Configuration

Defaults work on Docker Desktop. Optionally copy .env.example to .env and edit it.
Run `docker compose up -d --build --wait` again after changing configuration.
The .env file configures Compose. Native services use exported environment variables.

| Variable | Default | Purpose |
| --- | --- | --- |
| WEB_PORT | 5173 | Local Nginx port |
| OLLAMA_URL | http://host.docker.internal:11434 | Ollama base URL from inside Docker Desktop |
| EMBED_MODEL | all-minilm | Or qwen3-embedding:0.6b with a separate index |
| CHAT_MODEL | qwen2.5:1.5b | Local chat model supporting structured responses |
| LOG_LEVEL | INFO | Spring root logging level |

On Linux Engine without Docker Desktop, configure OLLAMA_URL for a trusted Ollama
service reachable from the container. Native Python defaults to 127.0.0.1:11434.
Document text and questions go to this URL. This is a local single-user deployment
without TLS or user authentication. Keep the published port on loopback.

### Operations

```sh
sh scripts/status.sh
docker compose logs -f --tail=50
docker compose down
```

The status command reports container state, API and Python health, model availability,
HTTP request metrics, JVM memory and uptime. Spring Actuator metrics are internal to
the Compose network. The public /api/health checks Spring and Python. The separate
/api/diagnostics endpoint checks Ollama model tags without running inference.
If it reports missing models, pull them on the host and click the sidebar status
indicator. Uploads, parsing and stored chat history remain available without Ollama.

Nginx access logs, Python request logs and Spring application logs use JSON.
Docker rotates each service's logs at 10 MB with three files retained.
The API and Python health checks intentionally do not require Ollama.

### Data and backups

`docker compose down` preserves the named volume. **Do not add --volumes** unless
you intend to permanently delete this Compose library. The volume includes uploaded
files, plaintext chat history, chunks and SQLite databases. Let background jobs
finish before stopping the services. To export a consistent local backup while stopped:

```sh
docker compose stop
umask 077
mkdir -p backups
docker compose run --rm --no-deps -T rag python storage.py audit
docker compose run --rm --no-deps -T rag python storage.py backup > "backups/knowledge-$(date +%Y%m%d-%H%M%S).zip"
docker compose up -d --wait
```

Archives are unencrypted. Keep them private and check that backup exited successfully.
Restore accepts only trusted v1 ZIP archives and requires a new documents directory.
Reindex any documents listed under `staleIndexes` after startup. To restore, use a fresh Compose project name and an empty
volume. Replace the archive path with your trusted backup. Stop the original stack
or use another WEB_PORT before starting the restored project.

```sh
docker compose -p restored run --build --rm --no-deps -T rag python storage.py restore < backups/your-archive.zip
WEB_PORT=5174 docker compose -p restored up -d --build --wait
```

### Automated checks

GitHub Actions runs the Compose checks on pushes and pull requests. Run either
command from the repository root with Docker Compose, curl and Python 3 installed.

```sh
sh scripts/verify-compose.sh
WITH_OLLAMA=1 sh scripts/verify-compose.sh
```

The first command deliberately disconnects Ollama. The second also tests real
inference, stream cancellation and background indexing with the default two models.
Each uses a unique project and test volume, recreates containers to check persistence,
and removes that test volume on exit. Override TEST_PORT if 15173 is occupied.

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
| POST /api/chats/{id}/messages/stream | Same body as messages. Returns newline-delimited JSON events for retrieving, agent, generating, draft, complete or error |
| DELETE /api/chats/{id}/generation | Stop the active stream for that chat. Returns 204 or 404 if already inactive |
| POST /api/jobs | Submit a JSON array of 1–5,000 document UUIDs. Returns 202 or 409 if another batch is running |
| GET /api/jobs | Read the latest batch as a document ID to stage mapping |

Each draft contains the full provisional text so far. A complete event contains
the saved chat. If the connection drops, refresh chats to check the last saved turn.

### Import a folder

1. Open **Documents → Import folder** and choose a local directory in a browser
   that supports folder selection. Nested files appear with their relative paths.
2. Review the list and uncheck any private files. The picker skips dot-prefixed
   files and directories, unsupported formats, empty files and files over 10 MiB.
   PDF, TXT and Markdown files are eligible. Spring validates each upload.
3. Edit the collection name if needed. It defaults to the folder name, up to
   80 characters. Choose **Import, chunk & index**. Keep Documents open until uploads
   finish and the background batch starts. Only successfully imported files
   enter the queue. Failed uploads remain in the picker for retry.
4. Wait for the progress bar to finish. Choose the collection in chat to
   limit answers to that collection. **Import only** defers indexing.
   For one file, use **Upload & index** or **Upload only**.

Imports are one-time copies. For example, selecting `Knowledge` with
`Work/notes.txt` and `Home/notes.txt` inside creates two documents in the
Knowledge collection. Filter Documents by `Work/` to find the first one.
Search results and new chat citations also show the relative path. Chat scope
still applies to the whole collection. Moving a document between collections
keeps its original subfolder label. Downloads use the current filename.

The browser sends the subfolder label without the selected root or absolute
path. The upload API accepts optional multipart `collection` and `relativeFolder`
fields alongside `file`. Use slash-separated subfolders up to 1,024 characters.
Spring stores the label as metadata. Old imports and saved citations without
folder metadata retain their filenames. Reimporting creates additional copies.
Existing collections with the same name are shared.

### Background batches

For existing files, filter Documents by collection or path and choose
**Chunk & index all visible**. This includes every matching document, even
if some checkboxes are selected. Clear the path filter to include the entire
collection. To narrow the batch, use **Chunk & index selected**. Failed jobs are preselected for retry.
Batches accept up to 5,000 files. The worker reuses existing chunks and checks
the current model and chunk revision before embedding. Use **Reindex** on an
individual file to force a rebuild. Spring runs one batch
at a time, sequentially, even if the tab closes. The UI polls every second during
a batch and shows queued, processing, indexing, done or failed per file. A failure
does not block other files. The progress bar stays visible while scrolling through the batch and shows
the active file. Processing and indexing each count for half of a file. Entering
indexing credits processing even when existing chunks are reused. Failed files
count as finished and appear separately. The percentage measures batch progress,
not time remaining. Folder uploads have a separate file-count progress bar.
Spring saves job status in `jobs.json` and requeues unfinished jobs on startup.
Interrupted processing may run again. Check job status before resubmitting. Individual processing and reindex controls remain synchronous.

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

- The current hybrid rank merges the top 30 cosine and top 30 BM25 results
  using weighted reciprocal ranks with a cosine contribution. Exact identifiers
  and direct explanations can enter from deeper matches. Heading matches get
  a bonus, while link lists and source include blocks receive a penalty. Exact matches for all mixed letter-and-digit identifiers
  (such as INC-4821) take priority. The API's score remains raw cosine similarity.
- Text duplicates after Unicode normalization, case folding and whitespace
  normalization share one result. The highest-ranked copy supplies the citation.
- The service scans current vectors and ranks an in-memory candidate list using
  the persistent keyword index. This favors small local collections.
- TXT and PDF chunks prefer paragraph, line, sentence and word endings near the end of a window. To apply this to existing files,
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

The script tests 20 labeled queries against 16 temporary documents and requires
at least 90% hybrid top-1 accuracy. Both models scored 18/20 with cosine.
Hybrid ranking scored 19/20 with MiniLM and 20/20 with Qwen3.
This small fixture measures retrieval ranking only.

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

### Conversation memory in v1.11

Open **Chat memory** in the chat header to inspect the active topic and a chronological
summary (newest first). Expand an entry to see detected entities, list or table labels
and code identifiers. **Reset memory for this scope** starts a new context and keeps
the transcript, citations and older metadata on disk. Delete the chat to remove its file.

Try “Redis use cases”, switch to “What is JMM?”, then ask “Back to Redis, explain the
second one”. “Explain that code” uses the last recognized fenced example. Include a
topic name when multiple lists or snippets could match. Detection uses patterns and
can miss ambiguous references. Each answer still requires fresh retrieval.

Spring considers up to 16 cited turns per chat and scope, trimming older entries to
fit the 120,000-byte request budget. All documents, Unfiled and named collections
have independent contexts. Each entry requires matching document content, chunks
and collection. Older chats remain readable and start building memory on their
next cited reply. Summary labels are limited to 20 items per entry, eight entities
and one code label. The summary is extracted locally without a separate model call.

| Spring endpoint | Action |
| --- | --- |
| GET /api/chats/{id}/memory | Inspect valid entries, oldest first. Omit collection for all documents or use ?collection= for Unfiled |
| DELETE /api/chats/{id}/memory | Reset the selected scope with the same collection parameter |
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

The request uses the search contract below. Classic Ask considers up to five passages.
Ordinary prose requires a cosine score of at least 0.30. Exact mixed identifiers,
definitions, glossary entries and role examples can qualify below that threshold.
Link-heavy navigation is filtered unless it contains recognized evidence.
Short English definition questions may be answered directly from matching
sentences, including a matching acronym heading. Role questions can return
two cited examples. These extractive answers bypass generation. Other answers
use the local chat model and the selected passages.
It matches supporting quotes to the retrieved text after normalizing whitespace
and resolves source metadata from the index. If the model produces truncated
JSON or an answer that fails citation or numeric validation, Python retries once
with up to two passages from the original results. Exact identifier matches
take priority, then cosine similarity. The retry uses the same validation rules.
An explicit model abstention or an empty retrieval ends the request immediately.
A previous chat answer stays unchanged until you submit a new question.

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
TXT and PDF chunks contain up to 1,000 Unicode characters with 150 characters
of overlap within each page. Markdown uses non-overlapping sections and retains
short blocks up to 1,600 characters. A heuristic budget of 320 estimated tokens
can shorten these windows. The estimate counts four ASCII word characters or
one non-ASCII character or punctuation mark per token, rounded up per word.
Fenced blocks may stay together up to 2,400 characters and 640 estimated tokens.
Larger blocks are split. These estimates vary from actual model token counts. PDF page numbers start at 1. Blank pages are skipped.
OCR is not yet available.

- POST `/api/documents/{id}/chunks` generates or replaces `chunks.json` alongside the original after successful parsing.
- GET `/api/documents/{id}/chunks` returns the saved array of `index` (zero-based), `page` (null for text) and `text`. New Markdown chunks also include `section`. Missing results return 404.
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
Text must be UTF-8 without NUL bytes. PDFs must start with `%PDF-`. These checks cannot detect malware or guarantee successful extraction.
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

## Verify native v1.13

With both models installed, Ollama running and all three project services stopped and ports 18087, 8011 and 5173 free, run from the repository root.

```sh
(cd rag && .venv/bin/python -m unittest)
(cd web && npm ci && npm run build)
(cd api && ./gradlew test bootJar)
sh smoke.sh
```

The smoke test starts Vite and Spring, checks the 503 response through the proxy, starts Python, checks for 200 and tests document uploads through the proxy. It indexes sample text twice and restarts Spring and Python to verify persistence, checks semantic search, a cited answer and an unsupported question, then stops its processes and removes its temporary storage.

### Code and Mermaid in chat

Ask either mode to “Show a Java code example for PECS” or “Draw a Mermaid flowchart of the indexing process.” Answers still require evidence from the selected documents. You can also paste fenced Markdown directly into chat.

```java
List<? extends Number> producer;
```

```mermaid
flowchart LR
  Document --> Chunks --> Index
```

Use **Copy** for the block contents and **Source** to inspect a diagram. Complete fenced blocks in search results, citations and chunk previews have an **Original text** toggle. Partial source blocks stay plain. Diagrams render locally in a sandbox. Use simple Mermaid without configuration directives or front matter. Invalid or oversized diagrams fall back to source.
