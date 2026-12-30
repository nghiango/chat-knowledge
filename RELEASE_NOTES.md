# Chat Knowledge 1.13.0

This release targets one person running a local library. Keep the app on loopback.
It has no login or TLS. Local processes can access the API. Use trusted documents
and check citations before relying on generated answers.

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
