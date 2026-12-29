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
}
