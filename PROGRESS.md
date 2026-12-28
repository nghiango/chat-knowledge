# v0.2 · Document library

- [x] 1. Define scope. Spring owns local storage. React uploads and lists documents. Python stays independent until parsing in v0.3.
- [x] 2. Add multipart POST and list GET at /api/documents. Preserve duplicate names and validate uploads.
- [x] 3. Add a React file picker, feedback and persistent library view alongside health checks.
- [x] 4. Test file integrity, restart persistence, duplicates and invalid requests through the development proxy.
- [x] 5. Verify builds and document local usage and limitations.

## Verification log

| Check | Result |
| --- | --- |
| Gradle test and bootJar | Passed, Spring context starts |
| npm run build | Passed, React production bundle generated |
| sh smoke.sh | Passed, Python offline 503 and online 200 |
| Two uploads named notes.txt | Both returned 201 with separate IDs. Listing and bytes verified after restart |
| Empty file, unsupported extension, parent path | Each returned 400 |
| Oversized file | Returned 413 |

Browser interaction remains a manual check. Upload a document, reload the page
and confirm its name and size remain visible.

## v0.3 · Parsing and chunking

- [x] Plan on-demand processing for existing and new uploads. Keep uploads independent of Python.
- [x] Extract UTF-8 text, Markdown and PDF text in Python. Test overlap and page references.
- [x] Connect Spring to Python and persist successful results atomically.
- [x] Preview individual chunks in React.
- [x] Verify restart persistence and failure handling. Update setup instructions.

### v0.3 verification

- Passed four Python tests covering overlap, Unicode Markdown, invalid text and PDF page references.
- Passed Gradle test and bootJar, React production build and the v0.2 smoke checks.
- Passed processing through Vite, Spring restart, malformed PDF (422), Python outage (503) and unchanged saved results after failed processing.
- Browser navigation between chunks has not been manually verified.

Next milestone is v0.4, embeddings and vector storage.

## v0.4 · Local embeddings and vector storage

- [x] Plan explicit indexing of saved chunks. Keep parsing independent of model availability.
- [x] Verify a local embedding model and SQLite vector extension.
- [x] Implement transactional indexing with document, chunk and page references.
- [x] Connect Spring and React to indexing and status.
- [x] Test repeat indexing, failure recovery and persistence. Document setup.

### v0.4 verification

- Five Python tests passed, including rollback after a failed vector write, revision checks and document isolation.
- Gradle tests and packaging passed. Vite built the React app.
- Smoke tests passed through Vite and Spring with real local all-minilm inference. Two indexing requests produced one stored vector for the sample chunk after both services restarted.
- Previous upload, processing and outage checks passed. Browser clicks have not been manually tested.

Next milestone is v0.5, similarity search with source references.

## v0.5 · Semantic retrieval

- [x] Plan local query embeddings and cosine ranking across current document revisions.
- [x] Implement retrieval with source metadata and stale-index exclusion.
- [x] Connect Spring and React with a configurable result count.
- [x] Verify ranking, invalid input, missing sources and service outages. Update setup notes.

### v0.5 verification

- Six Python tests passed, including empty search, deterministic ranking, PDF source metadata, stale revision filtering before the result limit and missing content.
- Gradle tests and packaging passed. Vite built the React search form.
- The full smoke suite passed with local Ollama. A question about insect-assisted plant reproduction ranked pollination.txt first (cosine 0.557). Invalid requests returned 400 and offline Python returned 503.
- Browser interactions and source link navigation have not been manually tested.

Next milestone is v0.6, generating answers grounded in retrieved passages.

## v0.6 · Grounded answers

- [x] Plan single-turn questions over existing local indexes, keeping passage search available.
- [x] Install a local generation model and implement evidence checks.
- [x] Connect the Spring API and React answer view.
- [x] Test supported questions, insufficient evidence, invalid citations and outages. Document setup.

### v0.6 verification

- Nine Python tests, Gradle tests and packaging, and the React production build passed.
- Local Qwen answered the pollination question and cited the correct document. Saturn's orbit returned insufficient evidence.
- The first model prompt misclassified a missing daily flower count as answered. Requiring an explicit support flag corrected this case. Both abstention checks passed in the final smoke run.
- Empty query and offline Python returned 400 and 503. The v0.5 regression checks passed. Browser clicks remain unverified.

Next milestone is v0.7, conversation history and inline citations.

## v0.7 · Conversations

- [x] Plan local Spring-managed history, isolated chats and citations saved with each answer.
- [x] Add create, list, read, rename, delete and send APIs with durable writes.
- [x] Use recent conversation context for follow-ups and retrieve fresh evidence.
- [x] Build the chat interface with expandable inline references and retry feedback.
- [x] Test persistence, isolation, contextual answers, failures and management. Update documentation.

### v0.7 verification

- Ten Python tests passed. Spring tests, packaging and the React production build passed.
- The full smoke suite passed with Ollama, including a cited follow-up, stale-turn rejection, separate histories, rename, restart, deletion and unchanged history during a Python outage.
- Browser check with an isolated sample library passed. Sending a question created a named chat. Expanding reference [1] showed bees.txt, chunk 1 and the expected passage.

## v0.8 · Workspace redesign

- [x] Keep existing APIs and data. Plan dedicated views for chat, document search and library.
- [x] Build responsive navigation, composer, dark mode and Markdown answers.
- [x] Verify builds, desktop and mobile interactions, citations and theme persistence.
- [x] Document the changes and remaining limits.

### v0.8 verification

- Ten Python tests, Gradle tests and packaging, Vite build and full local smoke suite passed. Vite warned about Lucide's use client directives.
- Isolated browser checks at 1250 × 800 and 390 × 844 covered sidebar collapse, mobile drawer, new chat, search navigation, Markdown list rendering, citation preview, document link and dark mode after reload.
- Browser checks used temporary data and a Markdown fixture. The smoke suite exercised real Ollama generation.

Next planned milestone is v0.9, retrieval quality improvements.

## v0.9 · Retrieval quality

- [x] Plan hybrid search, boundary-aware chunks, multilingual embeddings, follow-up context and a reproducible comparison with cosine search.
- [x] Add BM25 ranking, exact identifier matching and duplicate suppression for existing indexes.
- [x] Add optional multilingual indexing, smarter chunk boundaries and longer follow-up context.
- [x] Evaluate both modes on a labeled local corpus and run regression tests.
- [x] Update UI labels and document migration and limitations.

### v0.9 verification

- Both embedding configurations passed 14 Python tests and the local end-to-end suite with real Ollama. Gradle tests, packaging and Vite production build passed. The existing Lucide directive warnings remain.
- On eight temporary documents and ten labeled queries both models improved from 8/10 to 10/10 top-1 accuracy, with mean reciprocal rank rising from 0.90 to 1.00. Exact incident IDs account for both improvements.
- Tests cover BM25, duplicate suppression, identifier boundaries, paragraph overlap, older conversation context and exclusion of stale sources. The new Reprocess button was build-checked, not browser-tested.

Next planned milestone is v0.10, document management.

## v0.10 · Document management

- [x] Plan backward-compatible single-collection membership and preserve existing duplicate uploads and chat snapshots.
- [x] Add rename, collection assignment, duplicate detection, download and deletion with both vector stores cleaned.
- [x] Scope retrieval before ranking in search, Ask and chat.
- [x] Add filtering, sorting, status and selected-file processing and indexing.
- [x] Verify with isolated fixtures and document lifecycle behavior.

### v0.10 verification

- Gradle tests and packaging, Vite build and 15 Python tests in each embedding configuration passed.
- The MiniLM smoke suite passed duplicate detection, byte-for-byte download, rename validation, collection scope for search, Ask and chat, deletion and rollback when Python was offline.
- A separate SQLite test verified deletion across both vector databases while retaining another document.
- Browser verification with two isolated files showed two indexed, zero failed. Filtering by filename showed only the matching indexed file.

Next planned milestone is v0.11, streaming and performance.

## v0.11 · Streaming and performance

- [x] Plan provisional chat drafts with final evidence validation, a Spring job queue and persistent keyword search.
- [x] Stream generation and implement cancellation without saving partial turns.
- [x] Move bulk parsing and indexing into background jobs with live status.
- [x] Persist FTS5 indexes and cache query embeddings. Measure retrieval latency.
- [x] Verify streaming, cancellation, job recovery on page reload and regressions. Document limitations.

### v0.11 verification

- All 19 Python tests passed with each embedding configuration. Gradle tests, packaging and the React build passed.
- MiniLM smoke tests with local Ollama verified cancellation without saving a turn, multiple draft events, one final cited turn, and a mixed batch with an invalid PDF.
- Browser reload during a two-file job restored live status. Both documents finished (334 and 1 chunks). The Stop control appeared during chat and the finished response cited bees.txt.
- The ten-query MiniLM fixture measured 17.81 ms median for uncached hybrid retrieval and 3.37 ms for repeated queries. Both ranked 10/10 expected documents first. This is a small local retrieval benchmark, not an end-to-end speed guarantee.
- The queue survives browser reloads only while Spring stays running. Query cache entries expire by eviction or Python restart.

Next planned milestone is v0.12, infrastructure and deployment.

## v0.12 · Local infrastructure

- [x] Inspect deployment environment. Use host Ollama on Docker Desktop and publish only the loopback Nginx port.
- [x] Build Spring, Python and React images with shared persistent storage and Compose configuration.
- [x] Add health checks, metrics, structured logs and model diagnostics.
- [x] Automate CI and verify startup, persistence and proxy streaming with isolated data.
- [x] Document startup, monitoring, backups and limitations.

### v0.12 verification

- Docker Desktop on ARM64 built all three images. Native Gradle tests and packaging passed. Python ran 21 tests locally and inside the image.
- Disposable stack with host Ollama passed model diagnostics, proxied streaming, cancellation, cited response, mixed background jobs and storage persistence after container recreation.
- The local CI path with Ollama intentionally unavailable passed health, model diagnostics, upload, parsing, internal Actuator metrics and volume persistence. Disposable volumes were removed.
- The GitHub Actions workflow is configured but has not run on GitHub. Backup and restore commands are documented and have not been exercised against a live library.
- The stack targets single-user Docker Desktop. Host Ollama and the selected models remain prerequisites for inference. Native and Compose libraries are separate.

Next planned milestone is v1.0, release hardening and validation.

## v1.0.0 · Local release checklist

- [x] Define the release target as single-user, loopback-only operation. Keep existing data and APIs compatible.
- [x] Harden browser access, request sizes and upload validation. Centralize model configuration.
- [x] Persist background job state and recover interrupted work after restart.
- [x] Build and exercise offline backup, restore and consistency checks in disposable storage.
- [x] Expand the labeled retrieval evaluation. Require at least 90% hybrid top-1 on each local model.
- [x] Run native and Compose tests, browser checks and document release decisions.

### v1.0.0 verification

- Spring tests and bootJar passed. All 23 Python tests passed under each embedding configuration. Native smoke passed, including recovery of a simulated interrupted job.
- The browser displayed the matching bees.txt passage and preserved the answer and citation after reload.
- Compose passed with host Ollama and with Ollama unavailable. Both runs verified offline ZIP recovery, audit and volume persistence. The inference run restored two documents and one chat with zero stale indexes.
- On 16 documents and 20 queries, cosine ranked the expected document first 18 times for each model. Hybrid scored 19/20 with MiniLM and 20/20 with Qwen3. MiniLM ranked the Tokyo–Kyoto result second. This fixture covers retrieval only.
- Local release scope and recovery procedures are in [release notes](RELEASE_NOTES.md). No tag or publication was performed.

### v1.0.0 · Makefile

- [x] Add one-command Docker startup, service management and isolated test targets. Document them in the README.
- [x] Verify default startup on port 15179, three healthy services, API connectivity, status and teardown in a disposable Compose project.
