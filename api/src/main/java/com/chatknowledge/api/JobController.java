package com.chatknowledge.api;

import java.io.IOException;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;
import jakarta.annotation.PreDestroy;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import tools.jackson.databind.ObjectMapper;

@RestController
@RequestMapping("/api/jobs")
class JobController {
    private final ChunkController chunks;
    private final Path root;
    private final Path journal;
    private final ObjectMapper mapper;
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private final Map<UUID, String> stages = new LinkedHashMap<>();
    private volatile boolean stopping;

    JobController(ChunkController chunks, @Value("${documents.root}") Path root, ObjectMapper mapper) {
        this.chunks = chunks;
        this.root = root;
        this.mapper = mapper;
        this.journal = root.resolve("jobs.json");
    }

    private void persist() throws IOException {
        Files.createDirectories(root);
        Path temp = Files.createTempFile(root, ".jobs-", ".tmp");
        try {
            Files.write(temp, mapper.writeValueAsBytes(stages));
            Files.move(temp, journal, StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
        } finally {
            Files.deleteIfExists(temp);
        }
    }

    private boolean pending(String stage) {
        return !stage.equals("done") && !stage.equals("failed");
    }

    @EventListener(ApplicationReadyEvent.class)
    synchronized void recover() throws IOException {
        if (!Files.exists(journal)) return;
        var type = mapper.getTypeFactory().constructMapType(LinkedHashMap.class, UUID.class, String.class);
        Map<UUID, String> saved = mapper.readValue(Files.readAllBytes(journal), type);
        stages.putAll(saved);
        stages.replaceAll((id, stage) -> stage.startsWith("rebuild") ? "rebuild" : pending(stage) ? "queued" : stage);
        submit();
    }

    private void submit() {
        stages.forEach((id, stage) -> {
            if (pending(stage)) worker.submit(() -> process(id, stage.startsWith("rebuild")));
        });
    }

    @GetMapping
    synchronized Map<UUID, String> status() {
        var visible = new LinkedHashMap<>(stages);
        visible.replaceAll((id, stage) -> switch (stage) {
            case "rebuild" -> "queued";
            case "rebuild-processing" -> "processing";
            case "rebuild-indexing" -> "indexing";
            default -> stage;
        });
        return visible;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.ACCEPTED)
    synchronized Map<UUID, String> enqueue(@RequestBody Set<UUID> ids) throws IOException {
        return enqueue(ids, false);
    }

    @PostMapping("/rebuild")
    @ResponseStatus(HttpStatus.ACCEPTED)
    synchronized Map<UUID, String> rebuild(@RequestBody Set<UUID> ids) throws IOException {
        return enqueue(ids, true);
    }

    private Map<UUID, String> enqueue(Set<UUID> ids, boolean rebuild) throws IOException {
        if (ids.isEmpty() || ids.size() > 5000 || ids.stream().anyMatch(Objects::isNull))
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        for (UUID id : ids) {
            if (!Files.isRegularFile(root.resolve(id.toString()).resolve("content")))
                throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        }
        if (stopping || stages.values().stream().anyMatch(this::pending))
            throw new ResponseStatusException(HttpStatus.CONFLICT);
        var old = status();
        stages.clear();
        for (UUID id : ids) stages.put(id, rebuild ? "rebuild" : "queued");
        try {
            persist();
        } catch (IOException error) {
            stages.clear();
            stages.putAll(old);
            throw error;
        }
        submit();
        return status();
    }

    private synchronized void stage(UUID id, String state) throws IOException {
        stages.put(id, state);
        persist();
    }

    private void process(UUID id, boolean rebuild) {
        try {
            if (rebuild) {
                stage(id, "rebuild-processing");
                byte[] data = chunks.parse(id);
                stage(id, "rebuild-indexing");
                chunks.replace(id, data);
                stage(id, "done");
                return;
            }
            if (!Files.exists(root.resolve(id.toString()).resolve("chunks.json"))) {
                stage(id, "processing");
                chunks.process(id);
            } else if (mapper.readTree(chunks.status(id)).path("count").asInt(0) > 0) {
                // Status is scoped to the current chunk revision and embedding model.
                stage(id, "done");
                return;
            }
            stage(id, "indexing");
            chunks.index(id);
            stage(id, "done");
        } catch (Exception failure) {
            if (failure instanceof InterruptedException) Thread.currentThread().interrupt();
            if (stopping) return; // The journal keeps interrupted work eligible for recovery.
            try {
                stage(id, "failed");
            } catch (IOException unavailable) {
                System.getLogger("jobs").log(System.Logger.Level.ERROR, "Could not persist job failure", unavailable);
            }
        }
    }

    @PreDestroy
    void shutdown() {
        stopping = true;
        worker.shutdownNow();
    }
}
