package com.chatknowledge.api;

import java.io.IOException;
import java.net.http.*;
import java.nio.file.*;
import java.time.Duration;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.Locale;
import java.util.UUID;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping(value = "/api/documents/{id}/chunks", produces = "application/json")
class ChunkController {
    private final Path root;
    private final RagClient rag;

    ChunkController(@Value("${documents.root}") Path root, RagClient rag) {
        this.root = root;
        this.rag = rag;
    }

    private Path directory(UUID id) {
        Path dir = root.resolve(id.toString());
        if (!Files.isDirectory(dir, LinkOption.NOFOLLOW_LINKS)) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        }
        return dir;
    }

    @GetMapping
    byte[] read(@PathVariable UUID id) throws IOException {
        Path chunks = directory(id).resolve("chunks.json");
        if (!Files.exists(chunks)) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        }
        return Files.readAllBytes(chunks);
    }

    @PostMapping
    byte[] process(@PathVariable UUID id) throws IOException, InterruptedException {
        byte[] data = parse(id);
        save(id, data, false);
        return data;
    }

    byte[] parse(UUID id) throws IOException, InterruptedException {
        Path dir = directory(id);
        String name = Files.readString(dir.resolve("name"));
        String kind = name.substring(name.lastIndexOf('.') + 1).toLowerCase(Locale.ROOT);
        HttpRequest request = rag.request("/parse/" + kind)
                .timeout(Duration.ofSeconds(30))
                .POST(HttpRequest.BodyPublishers.ofFile(dir.resolve("content"))).build();
        return rag.send(request);
    }

    private void save(UUID id, byte[] result, boolean index) throws IOException, InterruptedException {
        Path dir = directory(id);
        Path temp = Files.createTempFile(dir, "chunks-", ".tmp");
        try {
            Files.write(temp, result);
            if (index) indexBytes(id, result);
            Files.move(temp, dir.resolve("chunks.json"), StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING);
        } finally {
            Files.deleteIfExists(temp);
        }
    }

    @GetMapping("/index")
    byte[] status(@PathVariable UUID id) throws IOException, InterruptedException, NoSuchAlgorithmException {
        String revision = HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(read(id)));
        return rag.send(rag.request("/index/" + id + "/" + revision)
                .timeout(Duration.ofSeconds(10)).GET().build());
    }

    @PostMapping("/index")
    byte[] index(@PathVariable UUID id) throws IOException, InterruptedException {
        return indexBytes(id, read(id));
    }

    void replace(UUID id, byte[] data) throws IOException, InterruptedException {
        // Keep the previous chunks readable until the embedding transaction succeeds.
        save(id, data, true);
    }

    private byte[] indexBytes(UUID id, byte[] data) throws InterruptedException {
        return rag.send(rag.request("/index/" + id)
                .timeout(Duration.ofMinutes(5))
                .POST(HttpRequest.BodyPublishers.ofByteArray(data)).build());
    }
}
