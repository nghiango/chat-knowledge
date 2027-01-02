# Chat Knowledge

## v1.31.0 · Docker Desktop quick start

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

### Optional local semantic reranking in v1.31

Run `make up-semantic` to start the stack with a local MiniLM cross-encoder. Run `make` to return to the standard stack. Wait for import jobs to finish before switching. No reindex is needed. The optional Docker image adds ONNX Runtime and a tokenizer. On first use the setup script downloads checksum-pinned MS MARCO MiniLM L-6 v2 weights and tokenizer into `.models/miniLM`. The app reads the model locally. If you have configured an external `RERANK_URL`, that endpoint takes precedence. Clear it before using local scoring.

The optional ranker scores eligible Markdown passages in the first 12 results after expansion. It preserves an exact definition at rank one and moves near duplicates behind distinct results. Numbers, negation and inline code help distinguish similar passages. Outlines, multiline searches and mixed letter-number identifiers bypass this pass. Search diagnostics show raw reranker scores on scored passages. The scores are relative to the query and do not express confidence. The query and passage share a 512-token input, so a late detail can be truncated. If local inference fails, the app keeps the input ordering of the wider candidate window and logs a warning.

**Reproduce the comparison**

Install `qwen3:4b`, `qwen3:8b` and the active embedding model in local Ollama. Run `make compare-ranking` with the library unchanged. It runs ordinary Adaptive twice with evidence planning and external reranking disabled. Both runs use the same study bank, and the command rejects mismatched snapshots and eligibility. No generated answers or private excerpts go into the reports.

- `reports/study-ranking.md` compares the full pipeline with and without local semantic ranking. A second table replays the first scored candidate window from each applicable question to separate the effect of MiniLM from duplicate handling.
- `reports/study-baseline.md` and `reports/study-cross.md` show per-case grades, likely failure stages and the separate holdout results. Missing models and scoring failures stop the comparison.
- Marker coverage measures two literal terms per question. It can overstate or understate relevance. Use independent answer grades and citation support when deciding whether to enable the ranker.

### Evidence planning in v1.30

Select **Adaptive + evidence plan (beta)** in Search or a new Chat. Ordinary Adaptive keeps its previous behavior. Ask “How do ArrayList and LinkedList differ in indexed access?” Open **Retrieval confidence** to inspect each search and **Answer checks** to see which checks ran. An accepted plan shows two statements in **Evidence by claim**. Both may use the same source if it supports both facts.

For eligible standalone comparisons and conditional questions, Adaptive keeps the comparison dimension with both subjects or asks the local model for two search phrases based on the question. It looks up each fact separately within the selected collection. The model selects one supporting Markdown passage per fact before drafting. It then checks the selected source sentences together for relevance and completeness before joining them verbatim. Conflict and grounding checks can reject the proposed answer. If planning fails, the usual Adaptive path continues without using the discarded passages in the draft.

The extra pass can add two searches and up to three model calls. It has a 55-second planning budget within the existing Adaptive request deadline. Follow-ups, detailed or explicitly formatted responses and alphanumeric identifiers skip this pass. Simple pairs and explicit multi-part questions retain the existing Agentic route. English phrasing, overlapping subject names and omitted context can limit coverage. Reviews use the selected answer model and can still miss errors. No model installation or reindex is needed for chat.

The first full study found that many accepted excerpts still missed part of the question. The smaller model passed 38/106 cases with planning, down from 40/106 in v1.29. The 4B model passed 53/106 with planning. The v1.31 ranking report includes the corresponding ordinary Adaptive baseline.

The v1.30 study commands exercise the opt-in planner. Run `make compare-study` with both answer models and the v1.29 reviewer installed. This runs both full studies sequentially, including holdout cases. Keep the library unchanged through both runs. The paired report at `reports/study-comparison.md` checks the snapshot and eligibility before comparing models. Each underlying study also compares against the last compatible baseline when available.

### Generalization benchmark in v1.29

Use this offline check to measure Adaptive on your current Markdown library. Start the updated stack with `make` and install the separate local reviewer with `ollama pull qwen3:8b`. The default answer model is `qwen2.5:1.5b`. Allow time for answer generation followed by a separate review pass. Normal chat settings and the live index are unchanged.

```sh
make evaluate-study
make evaluate-study STUDY_SPLIT=all
make evaluate-study STUDY_SPLIT=holdout STUDY_MODEL=qwen3:4b
```

- **Development** contains 84 questions. Use this default while iterating. The report lists missed requirements for these cases.
- **Holdout** reserves 24 different questions for release checks. Avoid tuning on those results. The bank is visible in `rag/study_cases.py`, so it is a fixed test set, not a secret or permanently unseen sample. Rotate it after using it for diagnosis.
- **All** evaluates both sets separately on one snapshot. Each set covers definitions, explanations, comparisons, troubleshooting, code and API usage, and questions requiring multiple documents. Code is assessed as text and never executed. The original `make evaluate-semantic` still covers the four unsupported probes.

Open `reports/study-qwen2.5-1.5b-all.md` for the full run or `reports/study-qwen2.5-1.5b-development.md` for routine checks. Each model and split has its own baseline. Successful runs save JSON and Markdown with version and timestamp under `reports/study-history/`. The previous run is compared only when the bank, schema, document snapshot, split, embedding, answer model and reviewer match. The report flags lost passes, gains and newly unavailable grades. Local model tags and runtime settings can change between runs. Generated answers, private passages and document paths stay out of the reports.

**Reading the scores**

- Candidate and eligible recall use two literal markers per question across all search attempts. Each marker contributes half. Multi-document matches must span two different files for full credit. This is an evidence proxy, not recall against human-labeled passages. A question is skipped if both markers cannot be found in one document, or across distinct documents for multi-document questions.
- The reviewer evaluates two required ideas and checks each claim against the cited passages. Completeness and factual support are separate. A true statement can be unsupported by its citation. The location check also verifies excerpts against the indexed file and chunk range. A multi-document pass needs citations from two distinct files.
- The report groups misses by likely stage. Evidence across separate chunks suggests a possible chunking issue. Missing candidates suggest retrieval. Lost candidates or incomplete citation selection suggest ranking. Missing facts despite sufficient citations suggest generation. Unsupported claims, invalid citations and rejected answers with sufficient evidence can indicate verification issues. Inspect these hypotheses before changing production behavior.
- Median and p95 times cover answer generation and retries, excluding offline review. Skipped cases stay visible outside the denominator. Timeouts and ungraded responses count against pass rate. The model reviewer can misjudge paraphrases and cannot independently establish real-world truth.

### Clearer explanations in v1.28

Select **Adaptive** in Chat or Search and ask a standalone question. For example, ask “How does the transactional outbox address Kafka dual writes?” Open **Evidence by claim** to see which passage explains the database write and which explains the relay. The same passage can support both steps.

Adaptive looks for a recorded change and a related follow-up action in Markdown prose already retrieved. For a named rule that allows a write only when an item is absent, it can also explain what happens when the item already exists. It leaves out unrelated examples.

A candidate adds one review by the selected model, capped at 18 seconds within the request budget. Quote, conflict and grounding checks still apply. If verification fails, Adaptive continues its existing answer path. The rules cover limited English wording and can miss other valid explanations. Follow-ups and explicit formatting requests skip this pass. No new model or reindexing is required.

### Knowledge gaps in v1.27

Choose **Adaptive** and ask a standalone question in Chat or Search. On an unverified response, the **Evidence check** panel explains what the selected index contains and suggests what to inspect next. Related document links show possible leads, separate from verified citations. The results reflect the collection and index at the time of the question.

- **No current index.** Check the collection, then process and index the intended Markdown folder.
- **Missing or scattered terms.** Check alternative names, or add a section that connects the concepts. A missing word can still be present under another name.
- **Retrieval gap.** A current Markdown chunk matches the terms but the selected passages did not establish the answer. Open the suggested document and inspect the indicated chunk.
- **Verification gap.** The system found related passages but could not verify the answer. Check explicit conditions, examples and conflicting facts before adding material.

The check searches the existing full-text index for up to six concepts using current revisions and collection filters. Adaptive can stop before generation for an empty scope, absent exact identifiers, simple backtick-quoted symbols or incomplete Java guarded-wait evidence. For these narrow checks it can also use eligible Markdown passages beyond the original shortlist. Ordinary prose can use synonyms, so weaker lexical signals alone do not block normal generation. Try “Why should a Java thread call wait inside a loop?” and inspect **Answer checks**.

API clients requesting diagnostics receive `diagnostics.gap` on eligible refusals. Classic and Agentic expose diagnostic guidance while preserving their existing answer routes. Multi-part, comparison and context-dependent questions may use the existing fallback message. No reindex or extra model is required.

### Evidence recovery in v1.26

Select **Adaptive** in Chat or Search. Try “Why add random jitter to Redis cache expiration times?” Open **Retrieval confidence** to inspect each search and **Answer checks** to see whether alternative evidence was accepted.

When an initial lookup fails or a standalone explanation omits a recognized technical concept, Adaptive can run one extra search within the same collection. For instance, it can search for “TTL” when the question says “expiration”. The vocabulary in `rag/recovery.py` is a small English list. An existing answer must involve at least two recognized concept groups to be reconsidered. Earlier chat turns, comparisons, multi-part questions, explicit formats and queries containing numbers or annotations skip this step.

The answer model selects up to three excerpts from eligible Markdown passages. Their text must match the sources and cover the requested concept groups. Checks for unsupported quantities, conflicting facts and a separate completeness review run before acceptance. A replacement must also improve the draft. If a check fails, Adaptive keeps its previous path. Only the final answer is saved. The extra search and up to two model calls can increase latency. Synonyms and reviewer judgments can still miss context.

Run `make evaluate-semantic` for paired grades. When `reports/semantic-v1.27.json` exists, the report lists gains and losses on shared study questions. It also counts alternative searches and accepted replacements. The live feature needs no extra model or index rebuild.

### Semantic evaluation in v1.25

Run `make check-semantic` for six fixed checks of your local Qwen 3 8B reviewer. It exits with a failure if a decision disagrees with its expected result. Run `make evaluate-semantic` to compare Adaptive answers on indexed Markdown. The comparison needs the running stack, the configured embedding model and three installed Ollama models (`qwen2.5:1.5b`, `qwen3:4b`, `qwen3:8b`). Allow several minutes for generation and review. Ordinary chat uses your existing settings.

Each answer receives the original pattern grade and a separate meaning-based grade. The reviewer sees claims and their allowed citations before a separate request checks two required ideas for each study question. A pass requires valid citation locations, support for every checked claim and a complete explanation. Unsupported deployment probes retain the strict abstention check. Invalid judge responses, timeouts after retry and inputs over the review limits appear as ungraded. Review time is excluded from answer timings.

Read [the comparison](reports/semantic-results.md) or [the JSON details](reports/semantic.json) after the run. Claim and citation numbers start at one. The JSON pairs each question’s two criteria with a pair of true or false judgments when the answer was graded. Markdown blocks can contain several assertions in a single check. Where no claim mapping exists, all final citations are considered together. The evaluator holds answers and passages in memory, sends them to your configured Ollama instance, and saves counts, questions, verdicts and citation positions. It uses a temporary snapshot and leaves chats and the live index unchanged.

Failure labels are estimates. A retrieval gap can mean that a useful passage was missed by the ten-excerpt sample. The reviewer can misinterpret paraphrases and shares a model family with one answer generator. Reviewers do not influence live responses. Use `make evaluate-adaptive` for the original comparison without the 8B model.

### Markdown retrieval in v1.24

Choose **Adaptive** in Chat or Search. For standalone explanations, try “How does Spring resolve ambiguous injection with @Qualifier?” or “Why must Java objects that compare equal return the same hashCode?” Inspect the cited section and chunk range to check the source.

- **Technical terms.** Explicit annotations, inline code, method calls, acronyms and mixed-case names can move an exact, case-sensitive match ahead of other eligible Markdown passages in a shortlist of up to 12.
- **Tables.** When a matched chunk overlaps a table, Adaptive can recover the header, separator and best matching row from the indexed source. The block must fit 1,100 characters. This also works for tables without a heading.
- **Related sections.** A short passage can include one adjacent sibling under the same heading when they share a query term and the neighbor covers at least two query terms. The combined passage stays within 1,100 characters. The citation spans both chunks when needed.
- **Wrapped prose.** Source extraction joins soft line breaks and can keep a short follow-on explanation with its preceding paragraph. It skips fenced code and avoids joining different list items. Verification still checks the original source with whitespace normalized.

No reindexing is required. Existing collection and revision checks run before context selection. These heuristics can miss synonyms, complex tables and distant sections. Follow-ups with history, direct definitions and outline requests keep their existing initial search.

### Answer completeness in v1.23

Choose **Adaptive** and ask a standalone question such as “How does Spring resolve ambiguous injection with @Qualifier?” Expand **Retrieval confidence** and **Answer checks** to see whether a focused search ran and whether it supplied the answer.

For eligible English Markdown questions starting with *why*, *how does/do/can*, *what does* or *where should*, the local model proposes search terms for the mechanism and result. Adaptive compares those terms with the Classic draft. If a detail appears absent it can make one additional search in the same collection. A single explicit annotation like `@Qualifier` triggers an exact annotation lookup in Markdown table rows instead. A model can select excerpts by number. Only verified source text can replace the draft. The normal Classic or Agentic path continues if the check finds no suitable excerpt.

The extra check can increase latency. It skips turns with chat history, explicit formatting requests, alphanumeric identifiers, and structured outlines. Word overlap can miss paraphrases or favor related details that do not fully answer the question. Check the linked passage. No model or index change is required.

When `reports/adaptive-v1.23.json` exists, `make evaluate-adaptive` also compares outcomes for shared study questions and lists recoveries, remaining misses and regressions.

### Adaptive answers in v1.22

Select **Adaptive** in Chat or Search. Both views share the setting and remember it in this browser. New browsers still start in Agentic. Adaptive uses your selected local model and existing index.

- **Classic first.** For a single question, Adaptive checks a Classic answer before showing it. Clarification requests and searches with no candidate evidence stop here.
- **Direct Agentic.** Recognized comparisons and multi-part questions go straight to the agent.
- **Escalation.** When candidates exist, a rejected draft, conflicting evidence or partial verification can trigger another search with the agent. Adaptive also checks coverage and unusually short explanations for ordinary prose. It skips these last two heuristics for structured sources and explicit formatting requests.

Expand retrieval details to see the route, reason and total searches. Streaming sends `routing` events while Classic drafts stay private. Only the final turn is saved. Adaptive uses automatic search budgets. It allows 175 seconds for routing and agent work, checking remaining time between steps. Calls already in progress can run longer. An unsuccessful retry can still end in insufficient evidence.

Run `make evaluate-adaptive` with Ollama, `qwen2.5:1.5b` and `qwen3:4b` installed and the stack running. Both models answer the same applicable study questions and negative probes on one temporary snapshot of indexed Markdown. Allow several minutes. See [results](reports/adaptive-results.md) and [stage details](reports/adaptive.json) after the run. These local files include question and source metadata. The comparison leaves your selected model, index and chats unchanged.

### Answer evidence and model comparison in v1.21

In Chat or Search → Ask, open **Retrieval confidence** and **Answer checks** to see the number of passages supplied and the outcome of generation and review. Some direct answers skip generation. A verification failure can mean the model supplied an unusable quote. A grounding failure means a draft failed the factual evidence checks. The trace omits prompt and draft contents.

For eligible Markdown questions, Classic selects contiguous excerpts of up to 1,100 characters around query terms so supporting explanations stay together. Agentic keeps its original first pass. If a single question remains unresolved, it can revisit the longer passages in the same scoped evidence pool to select source sentences. It requires an independent completeness and support review before returning them. This extra check stays within the existing time budget and is disabled for single-search requests. Structured results, explicit formatting requests, direct definition queries and mixed letter-number identifiers keep their previous excerpt handling.

If the first Classic response is unusable, the existing retry can select up to three complete lines from Markdown for explanations, comparisons, procedures and choices. The app resolves the selection against source text and applies verification and grounding. Explicit model refusals are final. A matching quotation alone cannot establish that an answer is complete.

Run `make evaluate-generation` with all three local models installed. The command uses one temporary Markdown snapshot and freezes five or fewer eligible passages per question before switching models. Each model gets one Classic generation attempt per question, followed by quote and factual checks. The output goes to `reports/generation-results.md` and `reports/generation.json`. The timings exclude search and include model loading when needed. Only an explicit model refusal earns credit on a fictional deployment probe. The command does not change the app's default model.

Run `make evaluate-markdown` to evaluate the full Classic and Agentic pipelines, including their retries. Each entry's `steps` records the stage, passage count and number of expected patterns present when applicable. Patterns are checked after retrieval and never included in prompts. Inspect the stage summary in `reports/markdown-results.md` to distinguish missing context from generation and verification failures.

### Evaluating a real Markdown library in v1.20

Run `make evaluate-markdown` with the app and Ollama running. Allow several minutes for both modes. The command opens the active SQLite index in read-only mode, backs it up into a temporary directory and includes only current `.md` documents in search. It requires enough temporary space for the database and the Markdown chunks. It does not reprocess files, rebuild embeddings or save conversations.

The suite asks five study questions each about Java, Spring, Kafka and Redis, plus one question per topic about a fictional deployment. A study question is skipped if no single document contains all expected markers. A fictional deployment question is skipped if its identifier appears in the notes.

Open `reports/markdown-results.md` for the topic breakdown and individual checks. See `reports/markdown.json` for details. The report includes the model names, document count, questions, expected patterns, timings and diagnostic results. It omits generated answers, document names and source passages.

- **Retrieval** records the first of ten search results that contains all expected patterns. A null rank means no single result matched all patterns. This standalone search is separate from the searches planned by Agentic.
- **Answers** use a limit of five. A study case passes if all patterns occur in the answer and across the cited passages, and all citations can be traced to the saved chunk ranges. The `missing` and `uncited` lists are zero-based positions in `markers`. Invalid citation positions start at one.
- **Abstention** requires insufficient evidence with no answer text or sources on a fictional deployment. A refusal on an available study question counts as a false abstention.

These measures screen for likely failures. A matching phrase can appear in a wrong answer, and a valid paraphrase may miss a pattern. A source location check cannot establish that every claim follows from the cited text. Keep the synthetic `make evaluate-quality` suite for controlled fact checks.

### Factual answer checks in v1.19

Classic and Agentic now check short factual answers against the passages cited for each claim. A recognized quantity such as “20 minutes” needs a matching value and unit in a source statement. “20 seconds” cannot support it. When the question identifies a single service, the statement must also name that service. A port needs explicit port evidence. Ownership questions require ownership wording and a matching answer term.

The checker prioritizes sources that support the quantity, drops redundant citations and updates claim links. Agentic applies this check even after a positive model review. Failed checks can produce **Insufficient evidence**. No reindexing or extra model is required.

The checks use English word patterns and common units. They can miss implicit references and may reject correct answers when the name appears only in a heading or another sentence. They do not infer unit conversions. Multiple entities can be ambiguous. Fenced code and Markdown table rows retain their existing verification. Treat streamed drafts as provisional until the final answer arrives.

Run `make evaluate-quality` to check the same synthetic questions as v1.18. See [PROGRESS.md](PROGRESS.md) for the comparison.

### Answer quality in v1.18

With the app and Ollama running, use `make evaluate-quality`. It runs Classic, Agentic and Adaptive against the same nine synthetic technical documents in a temporary index. Each mode answers eight single-fact questions, two questions requiring two sources, and four questions with missing evidence. The run uses the configured server models and leaves your saved library and chat history alone.

Open `reports/quality.json` and inspect cases where `passed` is false. The report includes fixture text, generated answers, cited document IDs, missing facts, invalid citation positions and review flags. The questions are separate from the 36 retrieval tuning questions.

| Measure | Interpretation |
| --- | --- |
| Completeness | Fraction of the 12 requested facts matched in answers. |
| Citation precision | Fraction of returned citations matching the fact, service, document ID, filename, chunk number and source text. A null value means no citations were returned. |
| Supported coverage | Fraction of the 12 requested facts both answered and cited. |
| Correct abstentions | Missing-evidence questions that returned insufficient evidence with no text or sources. |
| False abstentions | Answerable questions that returned insufficient evidence. |
| Flagged answers | Cases with unexpected values, service mismatches, possible negation or an answer where evidence was absent. |

When the engine supplies claim links, the grader checks their one-based positions against the fact in each claim. Otherwise it evaluates citations across the answer. Extra cited facts about the same service are recorded separately and add no completeness credit. Full credit for a case requires all requested facts with support, no invalid citations and no flags, or a correct abstention.

This is a deterministic check of known facts. Paraphrases may be missed and novel unsupported prose can escape detection. Review the actual answers before drawing conclusions. The command saves a report even when cases need review. For a nonzero exit on any failed case, run `docker compose exec -T rag python evaluate_quality.py --strict`.

### Passage reranking in v1.17

Search uses the new order automatically with the default settings. Existing chunks work immediately. In **Search**, open **Why this ranked #1** to check the original position and passage score when the second pass ran.

After expanding and deduplicating results, the app compares eligible passages within the first five. It rewards query terms in the text and final heading, adjacent query words, and explicit acronym expansions from the passage or the app’s technical aliases. Answered study prompts get more weight than lists of questions. Earlier results retain an advantage. Only the winning passage moves forward. The remaining evidence keeps its relative order. The passage score is a relative ordering signal. Cosine similarity and the evidence threshold stay unchanged. Requests for fewer than five results can inspect five candidates before trimming.

This step skips single-term definition questions, direct extractions at rank one, returned section outlines, mixed letter-number identifiers, multiline history, manual retrieval stages and configured external rerankers. It adds no model calls. A match outside the first five cannot move into them.

Run `make evaluate-reranking` to compare the previous and current automatic order on the indexed library. The report in `reports/reranking.json` includes ranks and timings for 36 study questions. This comparison disables external rerankers. To restore the v1.16 automatic order in the app, set `PASSAGE_RERANK=0` in `.env` and run `make`.

### Rebuilding a folder in v1.16

1. Open **Documents** and filter by folder path or collection. Check the displayed count.
2. Choose **Rebuild visible (N)** for all matches, or check individual files and choose **Rebuild selected (N)**.
3. Confirm and follow the progress bar. Failed files stay selected for retry. Open **View chunks** to inspect the parent range and any **Index context**.

Ordinary processing reuses existing chunks. Rebuild reads the originals again and updates the active embedding index. Existing files keep their current chunks until you choose to rebuild or reprocess them. Start with a small folder and check your common questions before rebuilding the whole library.

The splitter uses changes in nearby vocabulary and document structure to find topic boundaries. It requires no additional model. Short captions can stay with tables and fenced examples, including Mermaid. The index can include a source heading, introductory text or table header to help find a fragment. Search can return the surrounding passage (up to 3,000 characters in a section) and skips duplicate passages. Citations use source text.

Send a JSON array of up to 5,000 document IDs to `POST /api/jobs/rebuild`. Poll `GET /api/jobs` for per-file status. Interrupted jobs resume on restart. A rebuild stages the new chunks before indexing and replaces the saved chunk file after indexing succeeds. A changed revision invalidates old memory references and requires reindexing any other embedding model. SQLite and the filesystem commit separately. If a crash between writes leaves a document unavailable, retry its rebuild.

Run `make evaluate-chunking` with Ollama running to compare saved and freshly parsed chunks on a sample in temporary indexes. Results go to `reports/chunking.json`. For the full indexed library, run `docker compose exec -T rag python evaluate_chunking.py --full`. Both runs can take time because they embed documents locally. The 36 checks measure the rank of passages matching expected phrases. They do not evaluate generated answers. A sample can omit relevant documents.

### Local model selection in v1.15

Use **Answer model** in the sidebar to choose the generator for Chat and
Search → Ask. The selection is saved in this browser. Choose **Default** to
follow the server's `CHAT_MODEL`. Click the service indicator or refresh the
page after installing a model. Expand **Retrieval confidence** on a reply to
see its configured model. A direct source excerpt can bypass generation.

The optional local comparison models can be installed with these commands.

```sh
ollama pull qwen3:4b
ollama pull qwen3:8b
ollama pull qwen3-embedding:0.6b
```

The picker lists installed presets from `qwen2.5:1.5b`, `qwen3:4b` and
`qwen3:8b`. API clients may send one of those names in `chatModel` to
`/api/ask` or either chat message endpoint. Omission uses the server default.
Both Classic and Agentic use the request's model for all generation calls.
Qwen3 uses `think=false` to keep structured output within the answer budget.
Switching the generator leaves the embedding index and saved chats intact.

Embedding selection remains server-wide. Set `EMBED_MODEL` in `.env`, run
`make`, then use **Process & index** for the new model. Each encoder uses
a separate database. The default remains `all-minilm`.

Run `make evaluate-models` with all five models installed to write
`reports/models.json`. The embedding benchmark reads current indexed
revisions, excludes documents over 80 chunks and picks one lexical match per
study query plus the first 24 eligible IDs as background. It rebuilds both
indexes in temporary directories and checks that their sample fingerprints
match. Some questions can lack a matching passage in this sample.

The generation benchmark uses seven study questions on the full active
library and four library-loan fixtures, including two abstentions. Warm-up
is separate. Each result includes elapsed time, expected marker checks and
Ollama's reported disk and loaded model sizes. These are single-run system
measurements, not peak memory or a guarantee of answer quality. Some questions
resolve by extraction without invoking the generator. No answer bodies or
document texts are written to the report.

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

Run `make evaluate-hierarchy` with the matching study library to check all three modes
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

### Answer quality and timing in v1.14

Agentic verification groups up to four generated claims in a single local
model request. Each claim needs its own decision and valid passage positions.
Missing or malformed decisions cannot support a statement. If a batch rejects
every claim and no exact match survives, the highest-overlap claim can receive
one independent review when at least 70% of its terms appear in the passages.
Overlap alone cannot approve a claim. If a verified
partial draft has a distinct follow-up query and spare search capacity, the
agent can search once more. The supported subset remains available if that
search adds nothing or the replacement fails review.

When two eligible documents disagree about an otherwise identical statement
in the answer, the app can show both excerpts and links. This check recognizes
one changed numeric value or explicit negation with common auxiliary verbs.
It is limited to short prose from the selected scope and shows at most three
pairs. It cannot resolve which source is authoritative or detect every
paraphrase, condition, version difference or contradiction. The app marks a
disputed response as partial and excludes it from future conversation memory.

Expand **Retrieval confidence** for elapsed server time in milliseconds.
Agentic replies also show accumulated time per stage and the number of
dedicated claim review calls. The figures exclude browser rendering, Spring
persistence and network travel to the client. Total time includes local
orchestration. Stage times are rounded independently.

Run `make evaluate-latency` with the local study index to time nine questions.
The benchmark invokes the agent directly and checks answer markers and citation
positions. Run with the same corpus, models and machine load for comparisons.
One pass cannot establish a speedup or prove factual correctness.

### Claim evidence in v1.13

In Agentic chat or Search → Ask, expand **Evidence by claim**. Each entry
links to the supporting passages in that answer. A **Partial answer** notice
lists unanswered independent questions or counts omitted statements. Try
“What is JMM? What is NonexistentConceptZXQ?” against Java notes.

Direct excerpts use the existing source checks. Generated prose is split at
sentence and line boundaries. Bullets, tables, inline-code lines and fenced
blocks are checked as units to preserve their formatting. Exact matches use
the cited text. The local model reviews paraphrases against cited evidence,
with up to eight generated units in at most two initial calls and one optional recheck per draft. A single generated unit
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

API clients can send `"mode":"adaptive"`, `"mode":"agentic"` or `"mode":"classic"` to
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
- TXT and PDF chunks use topic changes and nearby paragraph, line, sentence and word endings. Use **Rebuild visible** to apply the splitter to an entire filtered folder.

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
The answer model is selected independently.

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
Fenced blocks and Markdown tables may stay together up to 2,400 characters and 640 estimated tokens.
Larger blocks are split. These estimates vary from actual model token counts. PDF page numbers start at 1. Blank pages are skipped.
OCR is not yet available.

- POST `/api/documents/{id}/chunks` generates or replaces `chunks.json` alongside the original after successful parsing.
- GET `/api/documents/{id}/chunks` returns the saved array of `index` (zero-based), `page` (null for text) and `text`. Markdown chunks can also include `section`, inclusive zero-based `parentStart` and `parentEnd`, and optional index-only `context`. Missing results return 404.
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

## Verify native v1.31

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
