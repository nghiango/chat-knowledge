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
