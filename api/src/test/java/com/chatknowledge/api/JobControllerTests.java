package com.chatknowledge.api;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import tools.jackson.databind.json.JsonMapper;
import static org.junit.jupiter.api.Assertions.*;

class JobControllerTests {
    @Test
    void largeBatchReusesCurrentIndexesAndCompletesMissingSteps(@TempDir Path root) throws Exception {
        var ids = new LinkedHashSet<UUID>();
        for (int i = 0; i < 101; i++) {
            var id = UUID.randomUUID();
            ids.add(id);
            var dir = Files.createDirectory(root.resolve(id.toString()));
            Files.createFile(dir.resolve("content"));
            if (i > 0) Files.createFile(dir.resolve("chunks.json"));
        }
        var stale = ids.stream().skip(1).findFirst().orElseThrow();
        var processed = new AtomicInteger();
        var indexed = new AtomicInteger();
        var chunks = new ChunkController(root, null) {
            @Override byte[] process(UUID id) { processed.incrementAndGet(); return null; }
            @Override byte[] status(UUID id) {
                return (id.equals(stale) ? "{\"count\":0}" : "{\"count\":3}").getBytes();
            }
            @Override byte[] index(UUID id) { indexed.incrementAndGet(); return null; }
        };
        var jobs = new JobController(chunks, root, JsonMapper.builder().build());
        try {
            assertEquals(101, jobs.enqueue(ids).size());
            for (int i = 0; i < 500 && !jobs.status().values().stream().allMatch("done"::equals); i++)
                Thread.sleep(20);
            assertTrue(jobs.status().values().stream().allMatch("done"::equals));
            assertEquals(1, processed.get());
            assertEquals(2, indexed.get());
        } finally {
            jobs.shutdown();
        }
    }

    @Test
    void rebuildDoesNotSkipIndexedFilesAndResumesAfterRestart(@TempDir Path root) throws Exception {
        UUID id = UUID.randomUUID();
        Path dir = Files.createDirectory(root.resolve(id.toString()));
        Files.createFile(dir.resolve("content"));
        Files.writeString(dir.resolve("chunks.json"), "old");
        var calls = new AtomicInteger();
        var mapper = JsonMapper.builder().build();
        var chunks = new ChunkController(root, null) {
            @Override byte[] parse(UUID next) { return new byte[]{42}; }
            @Override void replace(UUID next, byte[] data) {
                assertEquals(id, next);
                assertEquals(42, data[0]);
                calls.incrementAndGet();
            }
        };
        for (boolean resume : List.of(false, true)) {
            var jobs = new JobController(chunks, root, mapper);
            try {
                if (resume) {
                    Files.write(root.resolve("jobs.json"), mapper.writeValueAsBytes(Map.of(id, "rebuild-indexing")));
                    jobs.recover();
                } else {
                    jobs.rebuild(Set.of(id));
                }
                for (int i = 0; i < 100 && !"done".equals(jobs.status().get(id)); i++) Thread.sleep(20);
                assertEquals("done", jobs.status().get(id));
            } finally {
                jobs.shutdown();
            }
        }
        assertEquals(2, calls.get());
    }
}
