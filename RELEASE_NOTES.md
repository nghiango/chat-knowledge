# Chat Knowledge 1.31.0

This release targets one person running a local library. Keep the app on loopback.
It has no login or TLS. Local processes can access the API. Use trusted documents
and check citations before relying on generated answers.

## Changes in 1.31

- Added optional local cross-encoder scoring for expanded Markdown passages, with duplicate handling and score diagnostics. Use `make up-semantic` to enable it and `make` to return to standard ranking.
- Added `make compare-ranking` for paired Qwen 3 4B runs without evidence planning, plus a same-candidate retrieval comparison. The existing planner study remains separate.
- The 635-document run improved from 53 to 56 passes out of 106 overall. Holdout passes fell from 13 to 10 out of 24. Standard ranking remains the default.

## Changes in 1.30

- The opt-in **Adaptive + evidence plan (beta)** mode can search for two related facts independently, select a passage for each before drafting and verify the combined answer. Chat and Search expose both lookups and their checks.
- `make compare-study` evaluates Qwen 2.5 1.5B and Qwen 3 4B on matching Markdown snapshots. The paired report includes holdout and multi-document results, plan acceptance, claim support and response times.
- Existing defaults and stored data are unchanged. Extra planning can increase latency.

## Changes in 1.29

- Added a 108-question Adaptive study with separate development and holdout scores. Run `make evaluate-study STUDY_SPLIT=all` for a release baseline.
- Reports track evidence marker recall, answer completeness, factual support, citation locations, latency and likely failure stages. Compatible reruns identify regressions and save local history.
- Existing chat behavior, model defaults and stored documents are unchanged. The study requires a separate local Qwen 3 8B reviewer.

## Changes in 1.28

- Adaptive can connect a saved change with a later action and cite each step. It can explain the existing-item outcome of a named write-if-absent rule.
- Chat and Search show when these checks run. Only verified replacements reach the answer. Agentic remains the default.
- The semantic report counts accepted refinements and compares shared questions against the saved v1.27 run.

## Changes in 1.27

- Chat and Search explain likely documentation gaps, incomplete coverage, retrieval misses and verification failures. Related notes appear separately from answer sources.
- Adaptive checks exact identifiers, simple quoted symbols and Java guarded waits against the current scoped index before generating. Eligible matches outside the initial shortlist can supply additional evidence.
- The semantic evaluation compares against the saved v1.26 run and counts early stops and additional index matches. Existing indexes, model choices and browser defaults stay in place.

## Changes in 1.26

- Adaptive can retry a weak standalone explanation with technical synonyms and return verified Markdown excerpts. The lookup stays in the selected collection.
- Chat shows the alternative search in progress. Retrieval details separate total searches from the agent’s search budget.
- The semantic report tracks replacement attempts and compares both grades to a saved v1.25 run. Model defaults and existing indexes are unchanged.

## Changes in 1.25

- Compare pattern and semantic grades on the same Adaptive answers with `make evaluate-semantic`. The optional reviewer runs locally after both answer models finish.
- Inspect per-claim support and likely causes of incomplete answers. Run `make check-semantic` to test the reviewer against controlled examples.
- No changes to live answer generation, model defaults or the index.

## Changes in 1.24

- Adaptive gives eligible exact technical names priority and keeps table headers with matched rows. Related neighboring sections can share one source range.
- Markdown excerpt selection preserves wrapped explanations and short consequences across paragraph breaks.
- The Adaptive comparison now reads a saved v1.23 report. Existing indexes and model choices remain usable.

## Changes in 1.23

- Adaptive can search for missing mechanisms and consequences in standalone Markdown explanations. It can also extract a matching annotation row from a table.
- Chat shows progress during focused retrieval. Retrieval details list the extra search and excerpt checks.
- The Adaptive report compares individual outcomes with a saved v1.22 baseline when available. Existing defaults, indexes and collections stay in place.

## Changes in 1.22

- Choose Adaptive in Chat or Search to route comparisons directly to Agentic and retry weak Classic answers. Inspect the route under retrieval details. Existing defaults stay in place.
- Markdown evidence checks now accept quoted prose that omits paired bold markers when at least five words match exactly. Fenced code retains strict matching.
- Compare both local models through the complete Adaptive pipeline with `make evaluate-adaptive`. The synthetic quality suite now covers all three modes.
- No index rebuild or new model is required for ordinary use.

## Changes in 1.21

- Keep related Markdown sentences together in Classic. Let Agentic recover a supported excerpt after its original search and review steps fail to produce an answer.
- Allow a failed Classic draft to retry by selecting verified source sentences for eligible study questions.
- Inspect **Answer checks** in the retrieval details and compare stage coverage with `make evaluate-markdown`.
- Compare the three installed local models on fixed evidence with `make evaluate-generation`. No reindex or model change is required for regular use.

On the 20-question study suite Classic improved from 5 to 13 passes and Agentic held at 10. Classic missed the expected Redis jitter explanation it previously supplied. Agentic declined one more answerable question. Both modes declined all four fictional deployment probes. See [the progress log](PROGRESS.md) for measurement limits and model results.

## Changes in 1.20

- Run `make evaluate-markdown` to compare Classic and Agentic on 24 new questions using the current Markdown index.
- Review retrieval ranks, answer coverage, source checks and abstentions in `reports/markdown.json`. Missing topics are reported separately.
- This release adds evaluation only. The live index and production retrieval and answer behavior are unchanged.

## Changes in 1.19

- Check recognized numeric values and units together with the requested entity in cited statements.
- Require explicit support for ports and ownership. Abstain if an answer fails verification.
- Remove redundant sources for factual claims and update citation positions.
- Keep the existing library, embedding model and answer-quality fixtures unchanged.

## Changes in 1.18

- Run `make evaluate-quality` to compare Classic and Agentic on 14 independent questions per mode using a temporary index.
- Review fact coverage, citation precision, unsupported values and abstention behavior in `reports/quality.json`.
- This release measures existing behavior. It leaves the production answer and retrieval logic unchanged.

## Changes in 1.17

- Automatic search now compares the first five distinct passages after context expansion. No reindex or additional model is required.
- Search details show the passage score and original position for rescored results.
- Compare both versions with `make evaluate-reranking`. Set `PASSAGE_RERANK=0` and run `make` to disable this step.

## Changes in 1.16

- Rebuild a filtered folder or selected documents in one confirmed batch. Track progress and retry failures. Existing indexes remain unchanged on upgrade.
- Split long passages using structure and vocabulary changes. Keep short captions with code, diagrams and tables when they fit.
- Retrieve surrounding source text and inspect parent ranges and index context in Documents.
- Compare saved and rebuilt chunks locally with `make evaluate-chunking`.

## Changes in 1.15

- Choose an installed local answer model from the sidebar. Classic and Agentic share this browser preference. Each request is isolated and new retrieval details identify the selection.
- Run `make evaluate-models` to compare three generators and two embedding models. The embedding comparison uses temporary indexes.
- No migration or reindex is required for the existing defaults. Changing the embedding model requires indexing for that model.

## Changes in 1.14

- Agentic verification checks up to four claims together. A partial answer can trigger one recovery search within the selected budget.
- Conflicting numbers or explicit negation in otherwise matching statements can trigger a warning with both sources. Disputed answers stay out of conversation memory.
- Retrieval details show response time and Agentic stage timings. Run `make evaluate-latency` for the nine-question study benchmark.

## Changes in 1.13

- Agentic replies include expandable evidence for each claim in Chat and Search. Saved turns retain the mappings.
- Unsupported generated statements can be omitted. Partial answers show omitted counts and unanswered independent questions. Comparisons still require evidence for both sides.
- Reviews use the existing local model and can add latency. Existing documents and chat files need no migration.

## Changes in 1.12

- Agentic chat selects a search budget from the question or accepts a manual limit of one to six passes. The server ceiling is configurable with `AGENT_MAX_SEARCHES`.
- Comparisons reuse definitions already found. Follow-up searches target missing evidence and reserve space for a newly retrieved passage.
- Expand retrieval diagnostics to check the strategy, search purposes, effective limit and stopping reason. Classic remains a single search.

## Changes in 1.11

- Chat memory keeps topic, intent, entity and reference labels across restarts. Use “Back to Redis, explain the second one” to return to an earlier list.
- Inspect or reset memory from the chat header. Each collection has its own context. Missing or changed sources invalidate entries.
- Existing chats start accumulating memory with their next cited reply. No reindex or model download is needed.

## Changes in 1.10

- Short topic searches can combine rank lists, use supporting passages from the same document and filter near duplicates. Set `RETRIEVAL_STAGES=` to restore baseline ranking.
- Each embedding database automatically builds a source-linked glossary. Search diagnostics show available expansions and rank contributions.
- Classic and Agentic generation share an estimated evidence budget. Agentic follow-up searches stay independent of the initial fusion.
- New benchmark commands compare retrieval stages, a local cross-encoder and the two supported embedding models. Run `make` to upgrade. No reindex is needed.

## Changes in 1.9

- New chat turns and Search answers include expandable retrieval diagnostics. Standalone API clients can opt in with `"diagnostics": true`.
- Search shows hybrid score contributions and section priority. The agent can refine medium or low coverage searches within its existing budget.
- `make evaluate-report` compares isolated retrieval fixtures to the v1.8 baseline and checks answers in both modes. Inspect `reports/latest.json` for per-question results.
- Run `make` to upgrade. No reindex or chat migration is required.

## Changes in 1.8

- Classic and Agentic resolve common follow-ups using recent turns from the selected collection and require fresh sources.
- Agentic handles short comparisons, multipart requests, search rewriting and model-assisted intent classification.
- The new `clarification_needed` response carries a question and an empty sources array. API clients should allow this status alongside `answered` and `insufficient_evidence`.
- Run `make` to upgrade. Models, indexes and stored chat formats remain compatible. No query or answer translation was added.

## Changes in 1.7

- Markdown heading maps are cached by document revision and built during indexing or first retrieval. Restarting clears the cache.
- Long outlines, lists and tables can span multiple answer pages. Repeat the question with `page 2` to continue. Nested groups stay together and table headers repeat.
- Selected Spanish, French and Vietnamese list terms can match English headings. Extracted answers keep the original language.
- The hierarchy evaluation checks extracted lines against the cited passage in order. Existing indexes remain compatible. Run `make` to upgrade.

## Changes in 1.6

- Classic and Agentic can retrieve Markdown outlines, bullet lists and tables from matching sections, including legacy indexes.
- Queries can inherit topic names from parent headings. The agent receives nearby section names and expands its candidate pool for list questions.
- Citations retain section paths and chunk ranges. Run `make evaluate-hierarchy` to check both modes against the example study library.
- Run `make` to upgrade. No database changes or reindexing are required.

## Changes in 1.5

- Classic and Agentic adapt answer length and formatting to the question.
- Paired rules and definitions use labeled bullets. Multi-attribute comparisons can use Markdown tables.
- Both engines check for repeated prose, dangling example introductions and unclosed fences.
- Agentic review can request one extra synthesis and evidence check for readability.
- Code blocks support highlighting and copying. Mermaid diagrams have a sandboxed preview and a source view.
- Run `make` to upgrade. Existing chats, indexes and API request formats remain compatible.

## Changes in 1.4

[Agentic chat](README.md#agentic-chat) can reformulate a question, search
again within the same collection and check a draft against selected evidence.
It is the browser default. Classic mode remains available. The same model
writes and reviews generated answers, so source inspection remains important.
The existing volume works without reindexing.

## Changes in 1.3

Markdown imports preserve heading paths, short Q&A blocks and bounded code
examples. Search and chat can retrieve surrounding text from the same section
and show chunk ranges. Existing indexes support inferred paths immediately.
Reprocessing is optional and changes chunk boundaries. Review the
[section and citation behavior](README.md#v13-markdown-sections-and-citations)
before replacing an existing index. Run `make evaluate-technical` to include
the two deeper questions about memory visibility and generic wildcard bounds.

## Changes in 1.2

Hybrid retrieval combines independent semantic and keyword candidates. Short
definition questions can return cited excerpts directly, even when the embedding
score is low. Inspect **Why this ranked** in Search and run
`make evaluate-technical` to check Java study questions. Existing indexes
work unchanged. Definition matching uses English patterns and can miss
definitions split across chunks or confuse similar concepts.

## Changes in 1.1

Search now shows timing and result statistics. Hybrid retrieval filters overlapping
passages and handles partial Japanese and Chinese matches. Chat recognizes additional
follow-up cues and rejects unsupported numeric tokens. Existing indexes remain usable.
See [retrieval and answer checks](README.md#retrieval-and-answer-checks) for
optional reranking and evaluation instructions.

## Upgrade and recovery

1. Finish pending jobs and stop the old services. Keep a private copy of the
   previous library and configuration using the previous version's backup instructions.
2. Rebuild with `docker compose up --build -d --wait` using the same project name
   and model settings. Native and Docker libraries use separate storage.
3. Check service status, reopen a chat and search for a known passage. Spring
   saves background jobs and retries unfinished work after restart.
4. Follow [Data and backups](README.md#data-and-backups) for subsequent offline
   backups. The ZIP contains private content in plaintext. Restore to a fresh
   volume and verify the library before switching projects. Ollama models and
   environment settings must be provided separately.

For rollback, stop the new stack and run the previous code and configuration
against a separate copy of the pre-upgrade library. Keep the current volume
intact so later changes remain available.

## Compatibility and checks

Spring checks local host names and browser origins. Use the included proxy for
browser requests. Native clients should send a known content length for request
bodies. Ordinary requests are limited to 32 KiB, job submissions to 256 KiB and uploads to 10 MiB per file.
Text uploads require UTF-8 and PDF uploads require a PDF header.

Run the [native checks](README.md#verify-native-v14) and
`sh scripts/verify-compose.sh`. Set `WITH_OLLAMA=1` for the Compose inference
checks. The [progress log](PROGRESS.md) records the verification results.
