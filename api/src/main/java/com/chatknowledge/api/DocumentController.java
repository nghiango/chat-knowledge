package com.chatknowledge.api;

import java.io.IOException;
import java.nio.file.*;
import java.time.Instant;
import java.util.*;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/documents")
class DocumentController {
    record Document(String id, String name, long size, Instant uploadedAt, boolean processed) {}

    private final Path root;

    DocumentController(@Value("${documents.root}") Path root) {
        this.root = root;
    }

    @PostMapping(consumes = "multipart/form-data")
    @ResponseStatus(HttpStatus.CREATED)
    Document upload(@RequestParam("file") MultipartFile file) throws IOException {
        String name = file.getOriginalFilename();
        if (file.isEmpty() || name == null || name.length() > 255 ||
                name.contains("/") || name.contains("\\") ||
                name.chars().anyMatch(Character::isISOControl) ||
                !name.matches("(?i).+\\.(txt|md|pdf)")) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        }

        Files.createDirectories(root);
        String id = UUID.randomUUID().toString();
        Path staging = Files.createTempDirectory(root, ".upload-");
        try {
            try (var input = file.getInputStream()) {
                Files.copy(input, staging.resolve("content"));
            }
            Files.writeString(staging.resolve("name"), name);
            Document document = describe(staging, id);
            // Publish both files together so readers never see a partial upload.
            Files.move(staging, root.resolve(id), StandardCopyOption.ATOMIC_MOVE);
            return document;
        } finally {
            Files.deleteIfExists(staging.resolve("content"));
            Files.deleteIfExists(staging.resolve("name"));
            Files.deleteIfExists(staging);
        }
    }

    @GetMapping
    List<Document> list() throws IOException {
        List<Document> documents = new ArrayList<>();
        Files.createDirectories(root);
        try (var entries = Files.newDirectoryStream(root)) {
            for (Path entry : entries) {
                String id = entry.getFileName().toString();
                if (id.matches("[0-9a-f-]{36}") && Files.isDirectory(entry, LinkOption.NOFOLLOW_LINKS)) {
                    documents.add(describe(entry, id));
                }
            }
        }
        documents.sort(Comparator.comparing(Document::uploadedAt).reversed());
        return documents;
    }

    private Document describe(Path dir, String id) throws IOException {
        Path content = dir.resolve("content");
        return new Document(id, Files.readString(dir.resolve("name")), Files.size(content),
                Files.getLastModifiedTime(content).toInstant(), Files.exists(dir.resolve("chunks.json")));
    }
}
