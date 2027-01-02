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

## v1.14.0 · Answer quality and performance

- [x] Group up to four claims per call with separate verdicts and bounds checks. Omit malformed or unsupported decisions. A test verifies that three paraphrases use one call and a rejected claim is absent from the answer.
- [x] Detect explicit negation and single numeric disagreements between otherwise matching statements in different retrieved documents. Show both sources, mark the answer partial and skip memory for disputed results.
- [x] Allow one additional scoped search for an incomplete verified subset within the existing budget. Fall back to the supported subset when recovery adds no evidence. Keep completed reviews out of recovery.
- [x] Expose server duration, accumulated stage times and dedicated claim call counts. Added make evaluate-latency for reproducible local study runs.
- [x] First v1.14 measurement passed 8/9 in 21.18 s. The JDK/JRE draft dropped a runtime detail and triggered an unnecessary retry. Added extraction for paired roles in the same glossary passage, retaining multiline qualifications. Verified both entries in one search on the local library.
- [x] The conversational regression check caught a batch rejecting all three JMM visibility claims. Added one independent recheck for the strongest source match when every verdict is negative. The local test recovered a partial response with a cited statement on visibility and ordering. The marker check does not require a full explanation.
- [x] Passed 120 Python and 10 frontend tests, Spring tests and isolated Docker checks including persisted timings, scoped memory, backup and restore. Headless Chrome at 375 px verified the warning, source links and timing details with simulated conflicting documents.

| Local study run | Marker and citation checks | Median | Total | JDK/JRE |
| --- | ---: | ---: | ---: | ---: |
| v1.13 | 9/9 | 617 ms | 15,236 ms | 4,525 ms |
| v1.14 after paired extraction | 9/9 | 556 ms | 11,273 ms | 486 ms |
| v1.14 deployed | 9/9 | 535 ms | 10,899 ms | 482 ms |

One pass per build on the existing study index. JDK/JRE accounts for 4,043 ms of the 4,337 ms reduction from baseline to deployment. Marker and citation checks do not establish factual accuracy or a general batching speedup.

- [x] Deployed build passed 17 technical cases, four evidence fixtures, 14 hierarchy cases and the conversational checks.

## v1.15.0 · Local model selection and benchmarking

- [x] Installed local qwen3:4b and qwen3:8b. Exposed installed presets in the sidebar with browser persistence, isolated per-request selection for both answer modes, and model names in retrieval diagnostics. Qwen3 runs without thinking output to preserve the JSON response budget.
- [x] Added make evaluate-models and saved the original comparison in reports/models.json. The local study library had 635 documents and 7,467 chunks. Each encoder built a temporary index from the same 37 complete documents and 509 chunks. Matching fingerprints were verified. No production index was replaced.
- [x] Kept qwen2.5:1.5b and all-minilm as defaults. The larger generators were slower, and neither improved the original check count. Qwen3 embedding found one more top-ranked marker but tied on top-five retrieval and took longer to index and search.

| Generator | Study | Fixtures | Median | Total | Model on disk | Loaded size |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| qwen2.5:1.5b | 7/7 | 4/4 | 1.023 s | 18.841 s | 0.99 GB | 1.35 GB |
| qwen3:4b | 6/7 | 4/4 | 2.781 s | 69.874 s | 2.50 GB | 3.86 GB |
| qwen3:8b | 7/7 | 3/4 | 5.368 s | 90.969 s | 5.23 GB | 5.77 GB |

The seven study questions used the full active library. Four fixtures used a fixed local passage. Timings exclude model warm-up. The 4B model abstained on Kafka retry deduplication. The 8B model correctly stated that closing time was unspecified, but the app labeled it answered. The original score reflects that status failure. Added a conservative check for standalone lack-of-evidence messages. No unsupported conclusion was observed on that fixture.

| Embedding model | Top 1 | Top 5 | Top 10 | MRR | Median query | Index time | Index size |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| all-minilm | 17/36 | 25/36 | 28/36 | .562 | 51.7 ms | 13.8 s | 3.10 MB |
| qwen3-embedding:0.6b | 18/36 | 25/36 | 27/36 | .589 | 80.0 ms | 67.9 s | 5.74 MB |

The sample uses query-term overlap and a fixed background subset. Some targets can be absent. These single runs use phrase checks and expected abstention status. Direct extractions can skip generation, and partial answers can pass. Loaded sizes are Ollama snapshots, not peak system memory.

- [x] Rechecked the closing-time fixture with 8B after deployment. It returned insufficient_evidence with no sources and no memory entry. Retained the original comparison above.
- [x] Passed 126 Python tests, 10 frontend tests, Spring tests, isolated Docker integration, 17 technical checks, four evidence fixtures, conversational checks and 14 hierarchy checks. Mobile Chrome verified model persistence and requests to Chat and Search with simulated chat storage.

## v1.16.0 · Structure-aware chunking and folder rebuilds

- [x] Use vocabulary changes and document boundaries to split long text. Preserve captions, tables and fenced examples when they fit. No additional model is required.
- [x] Add source-derived indexing context and bounded Markdown parent ranges. Collapse duplicate passages and fill remaining search slots from lower ranks.
- [x] Add confirmed rebuilds for selections and filtered folders, per-file progress, restart recovery and retry after embedding timeouts. Preserve original files and keep existing chunks on upgrade.
- [x] Add a repeatable saved-versus-rebuilt benchmark and document migration and recovery in README.
- [x] Passed 133 Python tests, 10 frontend tests, Spring tests and isolated Docker checks. Chrome verified selected and visible rebuild requests, index context, parent ranges and progress with simulated documents.
- [x] Deployed locally and passed four evidence checks, 17 technical checks, conversational checks and 14 hierarchy checks on existing chunks.

- [x] Compared a local SQLite snapshot with a temporary rebuild of the same 635 documents using all-minilm. The live library was left unchanged. See `reports/chunking.json` for individual timings and ranks.

| Index | Chunks | Top 1 | Top 5 | Top 10 | MRR |
| --- | ---: | ---: | ---: | ---: | ---: |
| Saved | 7,467 | 30/36 | 33/36 | 36/36 | .880 |
| Rebuilt | 10,668 | 28/36 | 35/36 | 35/36 | .853 |

Five questions improved, five declined and 26 were unchanged. Ranks refer to the first passage matching an expected phrase. These checks do not measure generated answer quality. Keep the current index by default and test individual folders before wider migration.

- What is garbage collection? — 1 → 2
- How do Kafka producers avoid duplicate messages when retrying? — 7 → 3
- What is the difference between volatile and synchronized in Java? — 1 → 3
- Why does Java use both JDK and JRE? — 2 → 1
- Kafka retries and deduplication — 6 → 5
- Redis TTL expiry — 1 → 3
- How do I prevent stale reads in Java? — 9 → outside top 10
- Spring DI benefits — 2 → 1
- When is a Java object eligible for GC? — 4 → 2
- What does CAS do in concurrency? — 1 → 2

## v1.17.0 · Passage reranking

- [x] Start a controlled comparison on a private snapshot of the saved index and a temporary rebuild. Keep the live library unchanged.
- [x] Rerank the first five distinct passages after context expansion. Preserve top-five membership, exact identifiers and section outlines.
- [x] Expose ranking contributions and compare against v1.16 on both indexes.
- [x] Verify tests, deploy and run live retrieval checks.

### v1.17 retrieval results

Compared the same 36 questions before and after reranking on 635 documents with all-minilm. The saved and rebuilt runs replayed distinct passages from each index. A separate Docker comparison checks the live saved index. Reports are local in `reports/reranking-replay.json` and `reports/reranking.json`.

| Index | First match at #1 | Top 5 | Top 10 | MRR |
| --- | ---: | ---: | ---: | ---: |
| Saved, 7,467 chunks | 30 → 32 | 33 → 33 | 36 → 36 | .880 → .908 |
| Temporary rebuild, 10,668 chunks | 28 → 30 | 35 → 35 | 35 → 35 | .853 → .885 |

- Saved chunks improved for JDK/JRE and Spring DI benefits. Rebuilt chunks improved for garbage collection and volatile versus synchronized. All other first matching ranks stayed the same.
- The initial keyword-only experiment displaced direct definitions. Preserving direct extractions fixed that regression. Promoting only the winner keeps the order of supporting evidence stable.
- These are passage marker checks on the tuning set. They cannot establish answer quality on unseen questions. The benchmark requests ten results. Smaller requests can use a different retrieval depth and candidate pool.
- Existing indexes and originals remain untouched. No new model is required. Set `PASSAGE_RERANK=0` and run `make` to turn off this pass.

- Single-term definition questions retain their original order. This fixed a Java answer regression that passage markers missed. The final Docker run matched the saved-index replay question by question. Median retrieval was 516 ms before and 512 ms after in that run.
- Verified 143 Python tests, 10 frontend tests, Spring tests, isolated Docker integration and Chrome Search diagnostics. The final deployment passed four evidence fixtures, 17 technical checks, conversation checks and 14 hierarchy checks.

## v1.18.0 · Independent answer-quality evaluation

- [x] Review existing checks and separate the evaluation from the 36 ranking questions.
- [x] Run both answer modes against a temporary technical library with distractors and missing facts.
- [x] Check fact completeness, source identity, unsupported claims and abstention. Test the evaluator against deliberately flawed answers.
- [x] Publish the local report and verify the release.

### v1.18 first Docker run

Ran `make evaluate-quality` with all-minilm and qwen2.5:1.5b. The nine synthetic documents and 14 questions per mode are independent of the 36 ranking questions. The local report is `reports/quality.json`.

| Mode | Cases passed | Requested facts supported | Valid citations | Correct abstentions | False abstentions |
| --- | ---: | ---: | ---: | ---: | ---: |
| Classic | 9/14 | 8/12 | 8/11 | 4/4 | 3/10 |
| Agentic | 8/14 | 12/12 | 13/22 | 1/4 | 0/10 |

Agentic assigned Larch's retention period to Cedar, supplied an undocumented owner and treated Cedar's cache duration as a port number. Classic missed three answerable questions. Both modes included unnecessary citations. These observations are specific to this small synthetic suite. The evaluator uses known fact patterns and cannot detect every unsupported claim.

Passed 150 Python tests, 10 frontend tests, Spring tests and isolated Docker integration including backup, restore and persistence. Verified the deployed evaluator on both modes without changing the user's library or chat history.

## v1.19.0 · Evidence checks for factual answers

- [x] Preserve the v1.18 report and trace unsupported quantities and redundant citations.
- [x] Verify entities, properties and units against each claim's citations in both modes.
- [x] Check failure handling, source remapping and regressions.
- [x] Deploy and compare with the unchanged v1.18 evaluation suite.

### v1.19 Docker comparison

Verified identical fixture documents, questions, expected facts, all-minilm embeddings and qwen2.5:1.5b generation. The local comparison is in `reports/quality-comparison.json`. The original report is in `reports/quality-v1.18.json`.

| Mode | Cases passed | Supported facts | Valid citations | Correct abstentions | Unsupported answers flagged |
| --- | ---: | ---: | ---: | ---: | ---: |
| Classic | 9 → 11 of 14 | 8 → 8 of 12 | 8/11 → 8/8 | 4 → 4 of 4 | 0 → 0 |
| Agentic | 8 → 14 of 14 | 12 → 12 of 12 | 13/22 → 13/13 | 1 → 4 of 4 | 3 → 0 |

No previously passing case regressed. Classic still abstained on audit retention, queue identity and the combined retry count and delay. These are regression results on a small known suite. Single-entity detection and unit matching are heuristic. Cross-sentence references, ambiguous names and conversions remain limitations.

Passed 158 Python tests, 10 frontend tests, Spring tests, isolated Docker integration, four evidence fixtures, 17 technical checks, 14 hierarchy checks and the conversational suite. Deployed locally without rebuilding the personal index.

## v1.20.0 · Real-world Markdown evaluation

- [x] Inspect indexed file coverage and previous retrieval and answer fixtures.
- [x] Isolate current Markdown revisions and define a new Java, Spring, Kafka and Redis evaluation.
- [x] Compare Classic and Agentic retrieval, fact coverage, source provenance and abstention.
- [x] Verify the deployment and record results and limitations.

### v1.20 Markdown baseline

Ran `make evaluate-markdown` on 635 current Markdown files with all-minilm and qwen2.5:1.5b. No questions were skipped. A separate search returned all expected markers together at rank one for 14/20 study questions and in the top five for 19/20. The Java wait-loop question missed the top ten.

| Topic | Retrieval top 5 | Classic checks passed | Agentic checks passed |
| --- | ---: | ---: | ---: |
| Java | 4/5 | 1/5 | 4/5 |
| Spring | 5/5 | 2/5 | 2/5 |
| Kafka | 5/5 | 1/5 | 2/5 |
| Redis | 5/5 | 1/5 | 2/5 |

Both modes declined all four fictional deployments. Classic declined 10 study questions and Agentic declined three. All returned citation texts matched their saved Markdown ranges after correcting the evaluator for legacy chunk overlap. These checks measure pattern coverage and source provenance. They can miss paraphrases and do not establish factual correctness. A separate search can retrieve different evidence from the answer pipeline.

The final run supersedes the initial run. Classic passed six study questions initially and five on repeat, so individual answers can vary. Inspect the evidence supplied to generation and the reasons for rejection before changing the splitter. See `reports/markdown-results.md` and `reports/markdown.json`.

Passed 166 Python tests, 10 frontend tests, Spring tests and isolated Docker integration. Verified the deployed command end to end. The evaluator retries a timed-out answer once and keeps the previous report on failure. No user files were reindexed or chats saved.

## v1.21.0 · Answer quality and model comparison

- [x] Preserve the v1.20 Markdown results and confirm all three local models are installed.
- [x] Trace context selection, generation and rejection on the existing evaluation questions.
- [x] Improve Markdown evidence assembly and answer completeness without relaxing source verification.
- [x] Compare generation models with identical evidence. Verify both production modes and record regressions.

### v1.21 fixed-evidence comparison

On a temporary snapshot of 635 Markdown documents, each model received identical excerpts for 20 study questions and four fictional deployment probes. Each had one generation attempt without planner, direct extraction or answer retries. The same quote and grounding checks applied to each. Timing includes model loading when needed and excludes retrieval.

| Model | Study passes | Explicit probe refusals | Median time |
| --- | ---: | ---: | ---: |
| qwen2.5:1.5b | 4/20 | 1/4 | 3.90 s |
| qwen3:4b | 7/20 | 4/4 | 3.76 s |
| qwen3:8b | 8/20 | 4/4 | 9.75 s |

The 1.5B model's three other probe drafts were blocked by verification. The 4B model declined nine answerable questions. The 8B model had eight study drafts fail verification. Results apply to this corpus, prompt and run. Kept the default model unchanged. See `reports/generation-results.md` and `reports/generation.json`.

### v1.21 deployed Markdown results

Replayed the same study and fictional deployment questions with qwen2.5:1.5b and all-minilm. The labels and expected patterns matched the v1.20 report. The independent search still had 19/20 top-five matches.

| Mode | Study checks passed | Answerable questions declined | Correct probe abstentions | Invalid source locations |
| --- | ---: | ---: | ---: | ---: |
| Classic | 5 → 13 of 20 | 10 → 1 | 4 → 4 of 4 | 0 → 0 |
| Agentic | 10 → 10 of 20 | 3 → 4 | 4 → 4 of 4 | 0 → 0 |

- Classic passed nine questions it previously missed. It lost the Redis jitter question because its answer lacked the expected simultaneous-expiry or stampede wording even though the source matched. Nine of twelve source-selection retries passed the complete study check.
- The initial longer Agentic context dropped the study score to 6/20. Restoring the original synthesis path recovered all previously passing questions. The four new recovery attempts produced no additional approved answers. The Kafka outbox case changed from an incomplete answer to an abstention.
- All markers reached a generation context on 19 Classic and 18 Agentic questions. One Agentic request for the Spring rollback question needed a timeout retry. These are pattern checks on a small known suite. Source provenance does not guarantee semantic correctness.
- The controlled synthetic suite stayed at 11/14 Classic and 14/14 Agentic. Passed 176 Python tests, 10 web tests, Spring tests, isolated Docker integration, four evidence fixtures, 17 technical cases, 14 hierarchy checks and conversation checks. Verified the deployed Answer checks panel in mobile-width Chrome.
- Local reports are in `reports/markdown-results.md`, `reports/markdown.json`, `reports/markdown-v1.20.json` and `reports/generation-results.md`. No personal documents or embeddings were rebuilt.

## v1.22.0 · Adaptive answers

- [x] Preserve the v1.21 baseline and identify the Chat, Search and diagnostics integration points.
- [x] Route straightforward questions through Classic and escalate missing or incomplete evidence.
- [x] Compare 1.5B and 4B with full Adaptive generation and verification.
- [x] Verify routing, streaming, grounding, deployment and regressions.

### v1.22 results

Adaptive is opt-in. Chat and Search share the mode. Comparisons and multi-part requests can go directly to Agentic. Single questions start with Classic and can escalate when available evidence warrants another attempt. Only final answers enter chat history. Verification allows an exact prose quote to omit paired Markdown bold markers.

| Adaptive model | Study | Correct abstentions on probes | Invalid citation locations | Classic only | Escalated | Median |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| qwen2.5:1.5b | 13/20 | 4/4 | 0 | 19 | 5 | 4.8 s |
| qwen3:4b | 13/20 | 4/4 | 0 | 9 | 15 | 18.7 s |

- Both runs used one snapshot of 635 Markdown files. Each declined one study question. No case took the direct Agentic route in this suite. Timings include model loading and overlap with other local tests.
- The 1.5B outcomes matched v1.21 Classic on every question. The previous Agentic score was 10/20. Compared with Classic, 4B gained Java erasure, Kafka poison messages and Redis SET NX but lost Kafka ordering, Redis Lua and RDB versus AOF.
- Both missed Java wait loops, Spring @Qualifier, Kafka transactional outbox and Redis expiration jitter. Passing verification can leave a key concept unanswered. Pattern checks can also miss valid paraphrases. Keep Agentic and 1.5B as the defaults pending better coverage checks.
- Synthetic quality scored 11/14 Classic, 14/14 Agentic and 14/14 Adaptive. Adaptive covered all 12 expected facts and declined all four unsupported questions.
- Reproduce with `make evaluate-adaptive` and `make evaluate-quality`. Local reports are in `reports/adaptive-results.md`, `reports/adaptive.json` and `reports/quality.json`. No live index rebuild.
- Passed 184 Python tests, 10 web tests, Spring build and tests, isolated Docker integration, mobile Chrome mode persistence and PECS search, four evidence fixtures, technical, conversation and hierarchy regressions. One embedding call timed out during the first technical run. The full retry passed. Deployed locally on port 5173.

## v1.23.0 · Answer completeness

- [x] Preserve the v1.22 comparison and inspect seven missed study questions.
- [x] Detect missing explanation details and retrieve targeted evidence in Adaptive.
- [x] Check grounding, collection isolation, regressions and both models.

### v1.23 results

- Adaptive checks standalone explanations against question-derived mechanism and outcome terms. It can run one extra scoped search and select grounded excerpts. Follow-ups with history retain their existing route. Chat shows progress and retrieval details include the new checks.
- The full run on 635 Markdown files improved qwen2.5:1.5b from 13 to 14 of 20 (Redis SET NX), and qwen3:4b from 13 to 15 (Kafka outbox and Redis RDB versus AOF). Both retained all previous passes, declined all four negative probes and had zero invalid citation locations. These pattern checks cannot establish factual accuracy.
- The full run started before the annotation lookup was added. A separate recheck on 635 files passed Spring @Qualifier and the unsupported Spring probe with both models. These results are separate from the full scores. Java wait loops and Redis jitter remain shared misses. The smaller model also missed type erasure, outbox and poison messages. The larger model missed Kafka ordering and Redis Lua atomicity.
- Adaptive and Agentic passed 14/14 synthetic checks, Classic 11/14. Passed 191 Python tests, 10 web tests, Spring build and tests, isolated Docker integration and a mobile Chrome check on the deployed app. Chrome returned a cited @Qualifier answer after two searches. The isolated integration run preceded the table change. The final build included both new table tests.
- Local reports are in `reports/adaptive-results.md`, `reports/adaptive.json`, `reports/adaptive-annotation.json` and `reports/quality.json`. The saved baseline is `reports/adaptive-v1.22.json`. Defaults and the live index are unchanged.

## v1.24.0 · Markdown-aware retrieval

- [x] Save the v1.23 baseline and inspect section maps, extraction and table handling.
- [x] Preserve wrapped prose, table headers and related neighboring evidence.
- [x] Prioritize exact technical terms and verify provenance, regressions and study outcomes.

### v1.24 results

- Saved v1.23 as `reports/adaptive-v1.23.json` and `reports/adaptive-v1.23.md`. The full v1.23 baseline predates the separate successful @Qualifier recheck.
- Full Adaptive comparison on 635 indexed Markdown documents. Qwen 3 4B improved from 15/20 to 17/20, gaining @Qualifier and Redis Lua atomicity. Qwen 2.5 1.5B stayed at 14/20, gaining @Qualifier and missing the Spring singleton creation marker. A deployed recheck correctly explained one-time wiring at startup. The original automated score remains unchanged. Both models declined 4/4 unsupported questions with zero invalid final citations.
- Java wait loops and Redis expiration jitter remain misses for both models. The 4B model also missed Kafka ordering. The smaller model missed type erasure, outbox and poison messages. Pattern scores on these known questions cannot establish factual correctness.
- The full benchmark started before the final table deduplication and legacy overlap range fixes. In a separate audit, 2 of 120 initial hits had a range ending before the anchor chunk. After the fix all 120 matched the source across 24 questions, including 9 table changes and 5 neighboring section changes. No duplicate rows were observed in the final audit.
- Passed 199 Python and 10 web tests, Spring build and tests, isolated Docker integration, 21 deployed hierarchy checks and mobile Chrome @Qualifier search. Synthetic checks passed 11/14 Classic and 14/14 each for Adaptive and Agentic. The integration and synthetic runs preceded the final range adjustment. The final build, hierarchy checks and Chrome verification included it.
- Local reports are in `reports/adaptive-results.md`, `reports/adaptive.json` and `reports/quality.json`. No reindexing or change to defaults.

## v1.25.0 · Semantic answer evaluation

- [x] Preserve the v1.24 baseline and locate the answer, source and retrieval trace checks.
- [x] Add independent local claim and meaning checks alongside the original grades.
- [x] Compare both Adaptive models and diagnose Java wait loops, Redis jitter and Kafka ordering.
- [x] Validate failure handling, grounding and local deployment.

### v1.25 results

- The new offline comparison uses the same Adaptive outputs for the original pattern grader and the local Qwen 3 8B reviewer. Qwen 3 4B passed 17/20 by pattern and 16/20 by meaning. Qwen 2.5 1.5B passed 14/20 and 15/20 respectively. Both declined 4/4 unsupported probes with no invalid final citation locations. The reviewer marked 49/49 and 48/48 claim units supported. Source support alone does not establish relevance or completeness.
- The pilot accepted an incomplete explanation of jitter. Requiring two separate ideas per question fixed the controlled case. The revised reviewer passed all six synthetic checks. Reran the full 635-file comparison with the revised rubric. All 40 study answers received grades.
- Java wait loops failed for both models. The initial five passages lacked the condition-recheck explanation. The reviewer flagged retrieval for 1.5B and source selection for 4B after its additional search. Verify library coverage before tuning generation.
- Redis jitter was present in the initial results. The 4B model declined, while the smaller model explained spreading expiry times without naming the load spike. Kafka ordering evidence appeared in the second passage. The 4B reviewer pass deserves scrutiny because the fresh answer described partition ordering and missing keys but left same-key routing implicit.
- Inspected fresh responses for all eight grading disagreements. The reviewer recognized Spring one-time wiring and Java type erasure paraphrases. Its Redis NX rejection looks too strict given a clear only-if-absent answer. Fresh outputs can vary. No scores were manually overridden.
- Passed 208 Python tests, 10 web tests, Spring build and tests, and isolated Docker integration. The integration run preceded the two-part rubric revision. Final Docker build and local service health checks passed. The evaluator leaves chat defaults and the index unchanged.
- Reproduce with `make check-semantic` and `make evaluate-semantic`. Local results are in `reports/semantic-results.md`, `reports/semantic.json` and `reports/semantic-check.json`. The v1.24 pattern baseline remains in `reports/adaptive-v1.24.json`.

## v1.26.0 · Evidence-driven answer recovery

- [x] Preserve v1.25 scores and inspect Adaptive routing and evidence verification.
- [x] Add bounded English technical rewrites and independently checked excerpt recovery.
- [x] Test isolation, abstention and routing, then compare pattern and semantic outcomes.

### v1.26 results

- Adaptive can spend one extra scoped search on English technical variants. The answer model selects Markdown excerpts that pass grounding checks. A separate review must confirm completeness and improvement over an existing draft. Follow-ups, protected identifiers, conflicts and explicit formatting keep their earlier path.
- Preserved v1.25 at `reports/semantic-v1.25.json`. The first complete run recovered no answers. The Redis jitter example showed that the selector repeatedly picked numeric examples that failed grounding. Added preselection grounding, prioritized explanatory excerpts for why questions and separated review of refusals from draft comparisons.
- Rechecked all six rewrite-eligible study questions per model on a fresh 635-file snapshot. The combined report retains the unaffected questions and probes from the initial run. No previously passing case regressed. The comparison uses known questions, concurrent local inference and a model reviewer, so gains need independent validation.
- Qwen 3 4B improved from 17 to 18 of 20 by pattern and 16 to 17 by meaning. Three alternative searches produced one verified replacement, Redis expiration jitter. Qwen 2.5 1.5B stayed at 14 and 15 respectively, with one alternative search and no replacement. Both declined all four unsupported probes and returned zero invalid citation locations. Java wait loops remain unresolved. The semantic reviewer accepts the 4B Kafka ordering paraphrase, which still merits checking for explicit same-key routing.
- Passed 220 Python tests, 10 web tests, Spring build and tests, isolated Docker integration and 21 hierarchy checks. Isolated integration preceded the final excerpt changes. The final deployed build, hierarchy checks and mobile Chrome verification included them. Mobile Search returned the verified 4B Redis answer after three searches. No model default or live index changes.
- Local reports are in `reports/semantic-results.md`, `reports/semantic.json`, `reports/semantic-v1.26-initial.json` and `reports/semantic-recheck.json`. Run `make evaluate-semantic` for a full fresh comparison.

## v1.27.0 · Knowledge gap detection

- [x] Preserve the v1.26 baseline and identify pre-generation and diagnostics integration points.
- [x] Check current scoped Markdown evidence, distinguish likely gaps and suggest specific material.
- [x] Show explanations in Chat and Search and validate the Java wait-loop case, isolation and regressions.

### v1.27 results

- The new evidence check matches terms against the full-text index restricted to the same collection, embedding model and current file revisions. Unverified answers can show empty scope, missing terms, scattered evidence, retrieval misses or verification limitations. Related notes are suggestions, separate from citations.
- Adaptive can stop before generation for empty scopes, absent identifiers, simple backtick-quoted symbols and incomplete Java guarded waits. A narrow lexical match can recover eligible passages beyond the shortlist. Generic terms only guide diagnosis because spelling and paraphrases vary. No reindex, model change or translation.
- The initial Java wait-loop shortlist missed the relevant explanation in `topics/concurrency/exercises.md`. Both models cited a newly located passage. Qwen 3 8B accepted the 4B answer as a paraphrase. It found that the 1.5B excerpt explained predicate rechecking but left the reason for waking without a satisfied condition implicit. Both missed the original wording pattern.
- On all 635 Markdown files, Qwen 3 4B rose from 17 to 18 of 20 semantic passes. Qwen 2.5 1.5B held at 15/20. Pattern scores stayed at 18/20 and 14/20. No previously passing case regressed. Both declined all four unsupported identifier probes before generation, with no invalid citation locations. Median probe times were about 1.2 seconds for each model. These four examples do not establish general refusal accuracy or typical latency.
- Passed 229 Python tests, 10 web tests, Spring build and tests, isolated Docker integration including a saved gap diagnosis with no draft or memory, 21 hierarchy checks and a mobile Chrome check of the missing identifier and subsequent Java answer. Synthetic scores were 11/14 Classic and 14/14 each for Agentic and Adaptive.
- Run `make evaluate-semantic` to reproduce. See `reports/semantic-results.md`, `reports/semantic.json`, `reports/semantic-v1.26.json` and `reports/quality.json`. The full comparison used standalone queries. Later changes to history-aware diagnostic display were covered by tests.

## v1.28.0 · Answer quality refinement

- [x] Preserve the v1.27 comparison and identify the remaining 4B semantic misses.
- [x] Inspect source coverage and refine explanations with complementary cited evidence.
- [x] Validate both graders, grounding, streaming and deployment.

- Adaptive checks existing Markdown passages for a saved change and a later action, or a named only-if-absent condition. Each replacement requires quote matching, conflict screening, a support and completeness verdict from the selected model, and per-claim grounding. It adds at most one review call and no searches. Ambiguous wording, history and format-specific requests can bypass refinement.
- Passed 236 local Python tests, 10 web tests and the Docker integration suite including Spring, streaming, scoped saves and backup restoration. All 21 hierarchy checks passed. Mobile Chrome showed two cited claims for the transactional outbox and one for SET NX with no lock-release example.
- Synthetic questions passed 11/14 Classic and 14/14 each for Agentic and Adaptive. On 635 Markdown files, Qwen 3 4B improved from 18/20 to 20/20 by semantic review, passing both target questions. Pattern scoring stayed at 18/20. Qwen 2.5 1.5B rose from 14 to 15 pattern passes but remained at 15/20 semantic. The 8B reviewer still flagged the 1.5B outbox relay criterion despite the browser response mentioning a relay mechanism. Both models declined all four unsupported probes and had zero invalid citation locations.
- See `reports/semantic-results.md` and the saved `reports/semantic-v1.27.json` baseline. This small study uses a model reviewer and does not establish general accuracy. Agentic and the 1.5B model remain the defaults.

## v1.29.0 · Generalization benchmark

- [x] Inspect the 24-case Adaptive evaluation and keep it available unchanged.
- [x] Freeze a larger study set with separate holdout questions and source checks.
- [x] Measure retrieval, completeness, factual agreement, citation support and latency. Diagnose likely failure stages.
- [x] Run the local benchmark and verify regression reporting.

- The first full Adaptive baseline used Qwen 2.5 1.5B, Qwen 3 8B review and 635 Markdown files. Development passed 31/82 and holdout passed 9/24. Two development prompts lacked source markers and two reviews were ungraded. Adaptive answered 92 and declined 14. One of eight multi-document cases passed.
- The reviewer found 44 complete answers, 193/203 supported claims and six contradictions. All 145 citation locations were valid. Median answer latency was 5.15 seconds and p95 was 18.60 seconds. Marker recall was 95.3%, which can overstate relevant evidence when words occur incidentally.
- Likely stages across 64 graded failures were retrieval 19, ranking 16, generation 16 and verification 13. No cases triggered the chunking heuristic. These are tentative labels. Review passages manually before changing retrieval or chunk size. The broader study establishes a new baseline and cannot be compared directly to v1.28 scores.
- Verified 246 Python tests, 10 web tests, Spring tests, isolated Docker integration, local deployment and deterministic report rendering. Regression tests cover lost and gained grades, unavailable results and incompatible snapshots. Reproduce with `make evaluate-study STUDY_SPLIT=all`. See `reports/study-qwen2.5-1.5b-all.md`. No chat model, retrieval or index changes.

## v1.30.0 · Evidence planning

- [x] Review Adaptive routing, question splitting, citation checks and the v1.29 study baseline.
- [x] Plan two related evidence needs and retrieve scoped Markdown passages independently.
- [x] Check coverage before synthesis and ground each part separately. Expose progress in Chat and Search.
- [x] Compare both answer models against the frozen study and verify deployment.

- The planner searches for two related facts within the selected collection, checks both passages together and joins supported source sentences with individual citations. A pilot that generated paraphrases repeated comparisons and introduced unsupported details. The final implementation uses extractive answers. Failed plans fall back to Adaptive.
- Both models ran on the same frozen bank, embedding and 635-document snapshot. Two of 108 prompts lacked source markers. Qwen 2.5 1.5B passed 38/106 (8/24 holdout, 1/8 multi-document) and Qwen 3 4B passed 53/106 (13/24 holdout, 3/8 multi-document). The reviewer marked 192/203 and 202/203 claims supported, respectively. All citation locations were valid. Two 1.5B and one 4B responses remained ungraded. Median answer times were 4.06 and 8.13 seconds. Local tests overlapped parts of generation, so these timings are approximate.
- Only 3/13 accepted 1.5B plans and 5/8 accepted 4B plans passed independent review. Compared with v1.29, 1.5B gained one pass and lost three. No 4B baseline without planning exists for this bank. The planner is therefore opt-in for both models through **Adaptive + evidence plan (beta)**. Chat defaults and ordinary Adaptive behavior remain unchanged. Both benchmark runs exercised the planning path before it was put behind the mode selector.
- Verified 261 Python tests, 10 web tests, Spring and Docker integration, scoped streamed fallback, a single saved result, 21 hierarchy cases and mobile Chrome with two verified excerpts. Run `make compare-study` to reproduce. Reports are in `reports/study-comparison.md`, `reports/study-qwen2.5-1.5b-all.md` and `reports/study-qwen3-4b-all.md`.

## v1.31.0 · Semantic reranking

- [x] Inspect available local cross-encoder weights, existing retrieval and study harness.
- [x] Establish an ordinary Adaptive Qwen 3 4B baseline without evidence planning.
- [x] Score expanded passages locally and downrank redundant results.
- [x] Compare evidence coverage, answer quality and response time on matching snapshots.

- Both ordinary Adaptive runs used the same 635-document snapshot, Qwen 3 4B, all-minilm and an independent Qwen 3 8B reviewer. Planning and network reranking were disabled. Two of 108 cases were skipped and one was ungraded in each run.
- Standard ranking passed 53/106. Local MiniLM passed 56/106 with 13 gains and 10 losses on 105 paired grades. Complete answers rose from 54 to 59. Holdout passes fell from 13/24 to 10/24 and multi-document passes from 3/8 to 2/8. Supported claims fell from 205/206 to 198/202. All citation locations were valid.
- Average first-hit marker coverage rose from 75.0% to 79.2%. First-five coverage fell from 94.3% to 93.4%. Across 105 matched candidate windows, duplicate handling moved two near duplicates out of the first five after scoring. Marker coverage is a proxy.
- Median answer times were 8.02 and 9.11 seconds. P95 was 28.80 and 114.37 seconds. The reranked run slowed substantially late in generation. These are sequential end-to-end observations and do not isolate model inference cost.
- Standard ranking remains active. Verified both live Search API configurations, 269 Python tests, 10 web tests, Spring and isolated Docker integration. Run `make compare-ranking` to reproduce. See `reports/study-ranking.md`, `reports/study-baseline.md` and `reports/study-cross.md`.
