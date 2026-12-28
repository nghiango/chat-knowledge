# Chat Knowledge 1.0.0

This release targets one person running a local library. Keep the app on loopback.
It has no login or TLS. Local processes can access the API. Use trusted documents
and check citations before relying on generated answers.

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
bodies. Ordinary requests are limited to 32 KiB and uploads to 10 MiB per file.
Text uploads require UTF-8 and PDF uploads require a PDF header.

Run the [native checks](README.md#verify-native-v10) and
`sh scripts/verify-compose.sh`. Set `WITH_OLLAMA=1` for the Compose inference
checks. The [progress log](PROGRESS.md) records the verification results.
