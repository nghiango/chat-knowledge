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

## v1.1.0 · Retrieval quality

- [x] Improve multilingual retrieval and follow-up handling. Filter repeated passages.
- [x] Support a local cross-encoder endpoint with hybrid fallback.
- [x] Show search performance and add grounded answer checks.
- [x] Validate both embedding models, builds and integration. Document limitations.

### v1.1.0 verification

- All 29 Python tests passed under each embedding configuration. Compose built the services and passed streaming, jobs, backup, restore and persistence checks with Ollama.
- Hybrid top-1 remained 19/20 for MiniLM and 20/20 for Qwen3 on the same fixture. Reranking was disabled. Mocked responses covered ordering, exact IDs, invalid output and timeout fallback. No live cross-encoder was tested.
- The first answer evaluation invented an 11 am closing time. After adding numeric validation, both runs of make evaluate passed two supported and two unsupported questions. This is a limited regression check for the local chat model.
- React built successfully. Search timing and result statistics were not manually verified in a browser.

### Folder import

- [x] Review nested folder entries, filter files and import sequentially into an editable collection. Preselect up to 100 successes for processing and keep failures for retry.
- [x] Verify filtering and multipart requests with `node --test web/folder.test.js`. React build and `make test WITH_OLLAMA=1` passed, including collection assignment, indexing, recovery and download after recreation.
- The native browser picker was not manually tested. Imports are snapshots and preserve filenames only.

### Folder paths and citations

- [x] Retain subfolder labels on new imports. Show and filter paths in Documents, and include them in search and saved citations. Existing imports continue to show the filename.
- [x] Three Node folder tests, 29 Python tests and the React build passed. Docker integration verified rejection of parent traversal, nested citation persistence, restored folder metadata and downloads after restart.
- Folder labels are metadata. Chat scope remains collection-wide. The native folder picker was not exercised manually.

### Folder processing progress

- [x] Show a separate folder upload bar and a sticky batch bar below Process & index with the current file, phase, percentage, indexed count and failures.
- [x] Verify six Node tests and the production build. React markup checks passed for processing, indexing, success and failure. Vite's live reload socket was blocked during markup checks. Browser scrolling was not tested.

### One-click folder chunking and indexing

- [x] Queue all successful folder uploads by default. Preserve import-only mode and add single-file upload with indexing.
- [x] Separate all-visible and selected actions. Support 5,000 files per job, reuse existing chunks and skip current indexes.
- [x] Eight frontend tests and React build passed. Spring's 101-file test with a simulated chunk service verified one new file, one stale index and 99 current indexes. Docker integration passed with Ollama.
- [x] With real local embeddings, verified every stored chunk against two long test files, including both final markers (13 chunks per file). Browser clicks were not manually tested.

### Citation recovery for broad questions

- Reproduced an unmatched model quotation and truncated JSON for variants of “What is Java?”. Retrieval found relevant documents.
- Retry malformed or unverifiable answers once with a smaller subset of the same evidence. Preserve explicit abstentions, collection boundaries and source validation.
- All 32 Python tests passed with each embedding configuration. Rebuilt the local RAG service and verified cited answers through live streaming in both all-document and collection scopes and through Spring Ask. No chat turns were written by the checks.

## v1.2.0 · Retrieval quality overhaul

- [x] Fuse independent semantic and keyword candidates, prioritize definitions and penalize navigation.
- [x] Use exact evidence for short technical questions and show search diagnostics.
- [x] Test Java study questions and existing retrieval and abstention suites.
- [x] Verify local deployment and record limitations.

### v1.2.0 verification

- Rebuilt the local Compose stack using the existing 635 documents, embedding model and indexes. All three services reported healthy. Live Search and Ask returned the JMM and PECS definitions first and cited two producer examples.
- All 11 study questions matched the expected concept pattern at rank one and in a cited answer. This regression set was used during development and is not an independent accuracy estimate. PECS ranked 247th by cosine and second by keyword before fusion.
- Both embedding configurations passed 37 Python tests and four answer checks. The 20-query fixture retained hybrid top-one scores of 19/20 and 20/20. Eight frontend tests, production build and isolated Compose integration passed. Ranking diagnostics were verified via HTTP, not manually in the browser.
- Short English definitions use literal excerpts. Overlapping meanings can still require a narrower query. Existing conversations are unchanged.

## v1.3.0 · Structure-aware retrieval

- [x] Preserve Markdown sections, fenced code and question/answer blocks with bounded token estimates.
- [x] Retrieve matching child passages with surrounding section context and support legacy chunks.
- [x] Show section paths and chunk ranges in search, previews and saved citations.
- [x] Validate the deeper study questions, existing regressions and local deployment.

### v1.3.0 verification

- Dry-run parsing covered 635 Markdown documents. The new parser produced 10,592 chunks with 10,591 section labels. No existing chunks or embeddings were replaced.
- Temporary copies of the JMM and PECS documents produced 45 indexed chunks. Both fresh and existing indexes returned section citations for the visibility and wildcard questions. A trial answer repeated the PECS acronym without the explanation. Matching paired rules now return the cited read and write conditions.
- All 42 Python tests passed on both embedding configurations. Nine frontend tests, the React build, Spring tests and disposable Compose integration passed. Hybrid retrieval remained 19/20 on MiniLM and 20/20 on Qwen3. All four answer cases passed per run.
- The deployed stack reported three healthy services and 635 documents. Live technical evaluation passed 11 concept checks and both explanation checks. Verified section labels and ranges through HTTP and citation persistence in an isolated chat. Browser layout was not manually checked.
- Token counts are estimates. Oversized blocks can split, and inferred paths in older chunks can be ambiguous. These regression checks do not measure general answer accuracy.

## v1.4.0 · Agentic retrieval

- [x] Add a local search agent with bounded retries, collection isolation and citation checks.
- [x] Connect chat mode selection, progress and persisted search counts.
- [x] Compare both modes against the same local library and test abstention.
- [x] Validate the local deployment and record limitations.

### v1.4.0 verification

- Agentic mode is active in the browser by default. Classic remains selectable and is the default for clients omitting mode. Direct source extracts can finish in one search. Multi-step answers can use three collection-scoped searches and local model review.
- Baseline Classic returned no answer for ArrayList versus LinkedList and described consumer deduplication for producer retries. The agent returned two list definitions and identified producer IDs and sequence numbers after refining its search.
- The deployed stack passed all 17 Java study checks and four fixed evidence checks, including two abstentions. These are development regressions using expected phrases and citations. The reviewer uses the same local model and can miss errors.
- Verified both modes and an empty collection through the live API. All 635 documents remain. No reindex or chat migration was required. The isolated Docker suite passed both streaming flows, saved agent metadata, backup, restore and persistence.
- All 50 Python tests passed under each embedding configuration. Nine frontend tests and the production build passed. The mode selector was not manually exercised in a browser.

## Code blocks and Mermaid

- [x] Share fenced code highlighting, copying, and sandboxed Mermaid previews across answers, questions, citations, search results and chunks.
- [x] Add formatting guidance to Classic and Agentic synthesis while preserving citation and evidence checks.
- [x] Verify the production build, 51 Python tests and 10 frontend tests. Test Java copying, flowchart and sequence rendering, source switching and malformed input in headless Chrome with the production CSP.

## v1.5 · Structured and readable answers

- [x] Share response rules, intent detection, prompt composition and length guidance.
- [x] Format comparisons, technical examples and workflows across both engines.
- [x] Remove redundant prose and dangling lead-ins. Check readability during review.
- [x] Verify presentation, citations and regression suites.

### v1.5 verification

- 56 Python tests and 10 frontend tests passed. The web production build and Docker build including Spring tests succeeded. All three deployed services reported healthy.
- Both modes passed the four fixed evidence checks. Agentic passed all 17 Java study checks for expected phrases and citations. These checks do not grade every generated statement.
- Inspected live PECS guidance and ArrayList versus LinkedList. Both used an introductory sentence and two bold-labeled bullets. No saved chat or index migration was needed.

## v1.5 · Use-case retrieval fix

- [x] Reproduced abstention for “Redis Use cases”. Lua scripting outranked the matching parent, and the agent omitted headings from evidence.
- [x] Extract numbered child headings across Markdown chunks, preserve exact outline priority and verify one cited outline within the selected collection.
- [x] All 57 Python tests passed. Both question forms in Classic and Agentic returned 11 items from topics/redis/concepts.md through the deployed API. Agentic used one search. No reindex required.

## v1.6 · Hierarchical retrieval

- [x] Build a Markdown document map and rank headings within the selected collection.
- [x] Retrieve parents, sibling lists and tables across chunk boundaries with source ranges.
- [x] Use structure in Classic and Agentic answers and adapt retrieval depth.
- [x] Verify isolated fixtures, deployed queries and prior regressions.

### v1.6 verification

- 65 Python tests and 10 frontend tests passed. The production web build, Spring tests and Docker build passed.
- All 12 live hierarchy checks passed across both modes for Redis use cases, eviction policies, Spring propagation, Java collectors, Kafka delivery semantics and caching strategies.
- Wider planner context initially hurt Kafka retry and JDK/JRE explanations. Restricted nearby headings to broad list planning and retained focused retrieval for Agentic why/how questions. All 17 study checks and 4 fixed evidence checks then passed.
- Deployed locally without reindexing. The checks verify phrases and citations, not complete factual accuracy.

## v1.7 · Retrieval limits

- [x] Reuse verified document maps and invalidate them on change.
- [x] Page long sections and preserve nested list items and table headers.
- [x] Extend language coverage for list requests.
- [x] Validate citation fidelity, boundaries and live answer regressions.

### v1.7 verification

- 71 Python tests and 10 frontend tests passed. The app built and deployed locally. No reindex was needed.
- All 14 live hierarchy checks passed across Classic and Agentic. The 17 study checks and 4 evidence checks also passed.
- French and Vietnamese Redis use-case requests returned the original document and all 11 examples through the live Agentic API. Pagination, nested items and cache invalidation were verified with generated test documents.
- The cache is process-local. Language support covers selected phrases. Exact item checks measure extraction fidelity, not full semantic correctness.

## v1.8 · Query understanding

- [x] Resolve references in scoped chat history and request clarification when needed.
- [x] Expand technical terms, classify intent and refine weak searches.
- [x] Retrieve multipart evidence independently and verify coverage.
- [x] Verify live queries and run regression suites. No translation pipeline.

### v1.8 verification

- 80 Python tests and 10 frontend tests passed. Spring tests, production web build and local Docker deployment succeeded.
- Both modes resolved the third Redis use case using fresh evidence. Agentic returned a verbatim PECS Java example, answered JMM visibility, retrieved both JMM and PECS, and compared Redis and Kafka. An unsupported disadvantages follow-up abstained after an unrelated draft was found during preview.
- All 14 hierarchy checks, 17 study checks and 4 evidence checks passed. The isolated Compose suite verified scoped follow-ups, clarification after changing collection, streaming, cancellation, backup, restore and persistence.
- Reference resolution uses explicit patterns and bounded history. Term coverage is heuristic. No translation or reindex was introduced.

## v1.9 · Retrieval confidence and evaluation

- [x] Capture v1.8 all-minilm baseline on 20 isolated fixture questions. Hybrid top-1 19/20, Recall@5 and Recall@10 1.0, MRR 0.975. Cosine top-1 18/20 and MRR 0.95.
- [x] Add evidence levels, coverage, score details and attempt histories.
- [x] Show diagnostics in Search and saved chats.
- [x] Generate repeatable reports and verify both engines.

### v1.9 verification

- Deployed locally. 85 Python and 10 frontend tests passed, as did Spring tests and the production build. Chrome verified score details, the Redis outline trace and clarification. Isolated Compose checks confirmed that both streaming modes saved diagnostics and preserved collection boundaries.
- The all-minilm report matched v1.8 on all 20 ranking fixtures. Hybrid median 20.06 ms in this run, compared with 17.22 ms in the baseline run. These are single runs under different loads.
- Both modes cited the fixed library passage for the 14-day loan and 9 am opening, and abstained on the closing time and address. Reviewed the four generated answers against the passage. Each contained one supported fact. This small sample cannot estimate general claim accuracy.
- All 14 live hierarchy cases, query understanding checks, 17 Java study cases and 4 Agentic evidence checks passed. No ranking weights, embedding models or indexes changed.

## v1.10 · Advanced retrieval and reranking

- [x] Benchmark cross-encoder and embedding options locally.
- [x] Build a persistent, source-linked glossary and scoped query alternatives.
- [x] Compare document ranking, rank fusion, semantic redundancy and context budgets.
- [x] Verify both modes and enable only measured improvements by default.

### v1.10 study retrieval benchmark

Each row measures the first passage containing the expected markers across 36 study questions. No generated answer is graded in this comparison. The automatic policy was selected after inspecting these development cases. These are not held-out estimates. Timings are single local measurements and can vary with model warmup and concurrent work.

| Configuration | First | Top 5 | Top 10 | MRR@10 | Median ms |
|---|---:|---:|---:|---:|---:|
| Baseline | 29 | 33 | 36 | .857 | 522 |
| Multi-query | 30 | 33 | 36 | .875 | 689 |
| Document bonus | 28 | 33 | 35 | .845 | 489 |
| Semantic deduplication | 29 | 33 | 36 | .857 | 497 |
| Combined for all queries | 31 | 33 | 36 | .895 | 701 |
| MiniLM int8 cross-encoder | 27 | 33 | 35 | .815 | 828 |
| Automatic policy | 30 | 33 | 36 | .880 | 525 |

- Expanding agent rewrites led to abstention on JMM visibility. Keeping rewrites independent restored that answer. Applying all stages universally lost the expected Java definition. The automatic policy limits the changes to short topics.
- On the separate 20-question fixture set, all-minilm hybrid scored 19/20 first with MRR .975 and Qwen3 embedding scored 20/20 with MRR 1.0. Kept the existing embedding model and index.
- Automatic glossary migration identified 264 associations across 112 acronym keys in the local index. Scope and revision checks, conflicting expansions, replacement and deletion have regression tests.
- Final deployment passed 93 Python tests, 10 frontend tests, Spring tests, production build, 14 hierarchy checks, conversational checks, 17 study checks and 4 evidence checks. The v1.9 fixture report had no failures. Chrome showed the glossary source and rank contributions. The isolated Compose suite passed streaming, scoped follow-ups, backup, restore and persistence.

## v1.11.0 · Persistent conversation memory

- [x] Save topic, intent, technical entities, ordered labels and code references from cited answers. Resolve follow-ups and explicit topic returns before fresh retrieval in Classic and Agentic.
- [x] Separate contexts by chat and exact collection. Check content, chunks and collection before reuse. Preserve legacy transcripts and scoped reset positions across restarts and renames.
- [x] Add memory inspection and reset in the chat header. Document the 16-entry limit, extraction rules and reset behavior.
- [x] Passed 96 Python and 10 frontend tests, Spring tests, production build, conversation and Agentic evaluations. Isolated Compose verified scoped recall, reset, cancellation, backup, restore and persistence. Mobile Chrome checked dialog and reset with mocked chats. Existing local chat list loaded after deployment.

## v1.12.0 · Adaptive agentic search

- [x] Choose an automatic search budget by question type. Support explicit limits of 1–6 passes, capped by AGENT_MAX_SEARCHES. Leave Classic unchanged.
- [x] Reuse comparison definitions, retry uncovered question components and reserve fresh evidence for the next draft. Show strategy, purpose, effective limit and stop reason in chat diagnostics.
- [x] Passed 102 Python tests, 10 frontend tests, Spring tests and production builds. Isolated Compose passed a one-pass stream, cancellation, scoped memory, backup, restore and persistence.
- [x] Deployed locally. Passed conversational, hierarchy, 17 technical and four fixture checks. Mobile Chrome used live retrieval with simulated chat storage to verify Max 1 on JMM and Classic controls. Redis vs Kafka used three searches and JMM visibility used two. These checks cover selected phrases and citations only.

## v1.13.0 · Claim verification

- [x] Agentic responses now map extracted and reviewed claims to final source positions. Drop unverified statements, remove unused citations and disclose incomplete answers. Independent questions can return a supported subset. Comparisons still require both sides.
- [x] Preserve Markdown blocks, store claim data in Spring chat files and expose expandable passages in Chat and Search. No migration required for earlier turns.
- [x] Passed 110 Python tests, 10 frontend tests, Spring tests and production builds. The isolated Compose suite checked saved claim references, cancellation, scoped memory, backup, restore and persistence. Mobile Chrome checked a live JMM citation and a partial answer with an unknown second topic, using simulated chat storage.
- [x] The first technical run lost the garbage collection definition after a generated draft failed review. Added an exact-heading rule for emphasized summaries using the topic or a known alias. Tested indented source bullets and rejection of unrelated headings. Verified the direct quote against the local index.
- [x] Final deployment passed all 17 technical checks, four evidence fixtures, 14 hierarchy checks and the conversation evaluation. The checks measure selected concepts and citation behavior. Model judgments remain fallible.
