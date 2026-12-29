package com.chatknowledge.api;

import java.io.IOException;
import java.nio.file.*;
import java.time.Instant;
import java.time.Duration;
import java.nio.charset.StandardCharsets;
import org.springframework.http.ContentDisposition;
import org.springframework.http.ResponseEntity;
import java.util.*;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/documents")
class DocumentController {
    record Document(String id, String name, long size, Instant uploadedAt, boolean processed,
                    String collection, String relativeFolder, String duplicateOf) {}
    record Edit(String name, String collection) {}
    private final RagClient rag;

    private final Path root;

    DocumentController(@Value("${documents.root}") Path root, RagClient rag) {
        this.rag = rag;
        this.root = root;
    }

    @PostMapping(consumes = "multipart/form-data")
    @ResponseStatus(HttpStatus.CREATED)
    synchronized Document upload(@RequestParam("file") MultipartFile file,
                                 @RequestParam(defaultValue = "") String collection,
                                 @RequestParam(defaultValue = "") String relativeFolder) throws IOException {
        // A display label only. Never resolve it against the storage root.
        if (!relativeFolder.isEmpty() && (relativeFolder.length() > 1024 ||
                relativeFolder.contains("\\") || relativeFolder.contains(":") ||
                relativeFolder.chars().anyMatch(Character::isISOControl) ||
                Arrays.stream(relativeFolder.split("/", -1)).anyMatch(
                        part -> part.isBlank() || part.equals(".") || part.equals(".."))))
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        collection = collection.strip();
        validateCollection(collection);
        String name = file.getOriginalFilename();
        validateName(name);
        if (file.isEmpty()) throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        Files.createDirectories(root);
        String id = UUID.randomUUID().toString();
        Path staging = Files.createTempDirectory(root, ".upload-");
        try {
            try (var input = file.getInputStream()) {
                Files.copy(input, staging.resolve("content"));
            }
            validateContent(staging.resolve("content"), name);
            Files.writeString(staging.resolve("name"), name);
            if (!collection.isEmpty()) Files.writeString(staging.resolve("collection"), collection);
            if (!relativeFolder.isEmpty()) Files.writeString(staging.resolve("relativeFolder"), relativeFolder);
            String duplicate = null;
            for (Document existing : list()) {
                if (existing.size() == file.getSize() && Files.mismatch(staging.resolve("content"),
                        root.resolve(existing.id()).resolve("content")) == -1) {
                    duplicate = existing.name();
                    break;
                }
            }
            Document document = describe(staging, id, duplicate);
            // Publish both files together so readers never see a partial upload.
            Files.move(staging, root.resolve(id), StandardCopyOption.ATOMIC_MOVE);
            return document;
        } finally {
            Files.deleteIfExists(staging.resolve("content"));
            Files.deleteIfExists(staging.resolve("name"));
            Files.deleteIfExists(staging.resolve("collection"));
            Files.deleteIfExists(staging.resolve("relativeFolder"));
            Files.deleteIfExists(staging);
        }
    }

    @GetMapping
    synchronized List<Document> list() throws IOException {
        List<Document> documents = new ArrayList<>();
        Files.createDirectories(root);
        try (var entries = Files.newDirectoryStream(root)) {
            for (Path entry : entries) {
                String id = entry.getFileName().toString();
                if (id.matches("[0-9a-f-]{36}") && Files.isDirectory(entry, LinkOption.NOFOLLOW_LINKS)) {
                    documents.add(describe(entry, id, null));
                }
            }
        }
        documents.sort(Comparator.comparing(Document::uploadedAt).reversed());
        return documents;
    }

    private Document describe(Path dir, String id, String duplicate) throws IOException {
        Path content = dir.resolve("content");
        return new Document(id, Files.readString(dir.resolve("name")), Files.size(content),
                Files.getLastModifiedTime(content).toInstant(), Files.exists(dir.resolve("chunks.json")),
                Files.exists(dir.resolve("collection")) ? Files.readString(dir.resolve("collection")) : "",
                Files.exists(dir.resolve("relativeFolder")) ? Files.readString(dir.resolve("relativeFolder")) : "", duplicate);
    }

    private void validateContent(Path file, String name) throws IOException {
        if (name.toLowerCase(Locale.ROOT).endsWith(".pdf")) {
            try (var stream = Files.newInputStream(file)) {
                if (!Arrays.equals(stream.readNBytes(5), "%PDF-".getBytes(StandardCharsets.US_ASCII)))
                    throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
            }
            return;
        }
        try (var reader = Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
            char[] buffer = new char[8192];
            int count;
            while ((count = reader.read(buffer)) != -1) {
                for (int i = 0; i < count; i++)
                    if (buffer[i] == 0) throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
            }
        } catch (java.nio.charset.CharacterCodingException invalidText) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        }
    }

    private void validateCollection(String value) {
        if (value.length() > 80 || value.chars().anyMatch(Character::isISOControl))
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
    }

    private void validateName(String name) {
        if (name == null || name.length() > 255 ||
                name.contains("/") || name.contains("\\") ||
                name.chars().anyMatch(Character::isISOControl) ||
                !name.matches("(?i).+\\.(txt|md|pdf)")) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        }

    }

    private Path directory(UUID id) {
        Path dir = root.resolve(id.toString());
        if (!Files.isDirectory(dir, LinkOption.NOFOLLOW_LINKS))
            throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return dir;
    }

    @GetMapping(value = "/{id}/download", produces = "application/octet-stream")
    synchronized ResponseEntity<byte[]> download(@PathVariable UUID id) throws IOException {
        Path dir = directory(id);
        String name = Files.readString(dir.resolve("name"));
        var disposition = ContentDisposition.attachment().filename(name, StandardCharsets.UTF_8).build();
        return ResponseEntity.ok().header("Content-Disposition", disposition.toString())
                .header("X-Content-Type-Options", "nosniff").body(Files.readAllBytes(dir.resolve("content")));
    }

    @PatchMapping("/{id}")
    synchronized Document edit(@PathVariable UUID id, @RequestBody Edit edit) throws IOException {
        Path dir = directory(id);
        if ((edit.name() == null) == (edit.collection() == null))
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        boolean rename = edit.name() != null;
        String value = (rename ? edit.name() : edit.collection()).strip();
        if (rename) {
            validateName(value);
            String old = Files.readString(dir.resolve("name"));
            if (!value.substring(value.lastIndexOf('.')).equalsIgnoreCase(old.substring(old.lastIndexOf('.'))))
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        } else {
            validateCollection(value);
        }
        Path temp = Files.createTempFile(dir, "edit-", ".tmp");
        try {
            Files.writeString(temp, value);
            Files.move(temp, dir.resolve(rename ? "name" : "collection"),
                    StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
        } finally {
            Files.deleteIfExists(temp);
        }
        return describe(dir, id.toString(), null);
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    synchronized void delete(@PathVariable UUID id) throws IOException, InterruptedException {
        Path dir = directory(id);
        Path hidden = root.resolve(".deleting-" + id);
        Files.move(dir, hidden, StandardCopyOption.ATOMIC_MOVE);
        try {
            rag.send(rag.request("/index/" + id).timeout(Duration.ofSeconds(30)).DELETE().build());
        } catch (RuntimeException | InterruptedException failure) {
            Files.move(hidden, dir, StandardCopyOption.ATOMIC_MOVE);
            throw failure;
        }
        try (var files = Files.newDirectoryStream(hidden)) {
            for (Path file : files) Files.deleteIfExists(file);
        }
        Files.delete(hidden);
    }
}
