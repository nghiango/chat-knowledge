package com.chatknowledge.api;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import java.util.concurrent.*;
import jakarta.annotation.PreDestroy;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/jobs")
class JobController {
    private final ChunkController chunks;
    private final Path root;
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private final Map<UUID, String> stages = new ConcurrentHashMap<>();

    JobController(ChunkController chunks, @Value("${documents.root}") Path root) {
        this.chunks = chunks;
        this.root = root;
    }

    @GetMapping
    Map<UUID, String> status() {
        return Map.copyOf(stages);
    }

    @PostMapping
    @ResponseStatus(HttpStatus.ACCEPTED)
    synchronized Map<UUID, String> enqueue(@RequestBody Set<UUID> ids) {
        if (ids.isEmpty() || ids.size() > 100 || ids.contains(null))
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        for (UUID id : ids) {
            if (!Files.isRegularFile(root.resolve(id.toString()).resolve("content")))
                throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        }
        if (stages.values().stream().anyMatch(s -> !s.equals("done") && !s.equals("failed")))
            throw new ResponseStatusException(HttpStatus.CONFLICT);
        stages.clear();
        for (UUID id : ids) stages.put(id, "queued");
        for (UUID id : ids) worker.submit(() -> process(id));
        return status();
    }

    private void process(UUID id) {
        try {
            if (!Files.exists(root.resolve(id.toString()).resolve("chunks.json"))) {
                stages.put(id, "processing");
                chunks.process(id);
            }
            stages.put(id, "indexing");
            chunks.index(id);
            stages.put(id, "done");
        } catch (Exception failure) {
            if (failure instanceof InterruptedException) Thread.currentThread().interrupt();
            stages.put(id, "failed");
        }
    }

    @PreDestroy
    void shutdown() {
        worker.shutdownNow();
    }
}
