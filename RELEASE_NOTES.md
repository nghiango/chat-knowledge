# Chat Knowledge 1.4.0

This release targets one person running a local library. Keep the app on loopback.
It has no login or TLS. Local processes can access the API. Use trusted documents
and check citations before relying on generated answers.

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
