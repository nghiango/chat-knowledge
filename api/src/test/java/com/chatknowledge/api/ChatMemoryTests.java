package com.chatknowledge.api;

import java.net.http.HttpRequest;
import java.nio.file.*;
import java.util.*;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import tools.jackson.databind.json.JsonMapper;
import static org.junit.jupiter.api.Assertions.*;
import static com.chatknowledge.api.ChatController.*;

class ChatMemoryTests {
    @Test
    void validateRevisionsAndScopeAfterRestart(@TempDir Path root) throws Exception {
        var mapper = JsonMapper.builder().build();
        var doc = UUID.randomUUID().toString();
        var dir = Files.createDirectory(root.resolve(doc));
        Files.writeString(dir.resolve("content"), "Redis");
        Files.writeString(dir.resolve("chunks.json"), "[]");
        var memory = new Memory("Redis", "Explanation", List.of("Redis"), List.of(), "");
        var source = new Source(doc, "redis.md", "", 0, null, "", null, null, "Redis", .9);
        var rag = new RagClient("http://localhost") {
            @Override byte[] send(HttpRequest request) {
                return mapper.writeValueAsBytes(new Answer("answered", "Redis", List.of(source),
                        "classic", 1, Map.of(), memory, null));
            }
        };
        var controller = new ChatController(root, mapper, rag);
        var id = controller.create().summary().id();
        controller.send(id, new Message("Redis", 0, "", null, null, null));
        controller.send(id, new Message("Redis", 1, null, null, null, null));
        controller.reset(id, null);
        controller.rename(id, new Rename("Cache"));
        var reopened = new ChatController(root, mapper, rag);
        assertEquals(List.of(memory), reopened.inspect(id, ""));
        assertTrue(reopened.inspect(id, null).isEmpty());
        for (String file : List.of("content", "chunks.json")) {
            var path = dir.resolve(file);
            String original = Files.readString(path);
            Files.writeString(path, "changed");
            assertTrue(reopened.inspect(id, "").isEmpty());
            Files.writeString(path, original);
        }
        Files.writeString(dir.resolve("collection"), "Other");
        assertTrue(reopened.inspect(id, "").isEmpty());
        Files.delete(dir.resolve("collection"));
        Files.delete(dir.resolve("content"));
        assertTrue(reopened.inspect(id, "").isEmpty());
        assertEquals(2, reopened.read(id).turns().size());
    }
}
