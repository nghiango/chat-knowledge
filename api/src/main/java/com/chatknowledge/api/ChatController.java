package com.chatknowledge.api;

import java.io.IOException;
import java.net.http.HttpRequest;
import java.nio.file.*;
import java.time.Duration;
import java.util.*;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import tools.jackson.databind.ObjectMapper;

@RestController
@RequestMapping("/api/chats")
class ChatController {
    record Summary(UUID id, String title, long updatedAt) {}
    record Source(String documentId, String filename, int chunkIndex, Integer page, String text, double score) {}
    record Answer(String status, String answer, List<Source> sources) {}
    record Turn(String query, Answer result, String collection) {}
    record Chat(Summary summary, List<Turn> turns) {}
    record Rename(String title) {}
    record Message(String query, int expectedTurns, String collection) {}

    private final Path root;
    private final ObjectMapper mapper;
    private final RagClient rag;

    ChatController(@Value("${documents.root}") Path documents, ObjectMapper mapper, RagClient rag) {
        root = documents.resolve("chats");
        this.mapper = mapper;
        this.rag = rag;
    }

    private Chat save(UUID id, String title, List<Turn> turns) throws IOException {
        Files.createDirectories(root);
        Chat chat = new Chat(new Summary(id, title, System.currentTimeMillis()), turns);
        Path temp = Files.createTempFile(root, "chat-", ".tmp");
        try {
            Files.write(temp, mapper.writeValueAsBytes(chat));
            Files.move(temp, root.resolve(id + ".json"), StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING);
            return chat;
        } finally {
            Files.deleteIfExists(temp);
        }
    }

    @GetMapping
    synchronized List<Summary> list() throws IOException {
        Files.createDirectories(root);
        List<Summary> items = new ArrayList<>();
        try (var paths = Files.newDirectoryStream(root, "*.json")) {
            for (Path file : paths) {
                items.add(mapper.readValue(Files.readAllBytes(file), Chat.class).summary());
            }
        }
        items.sort(Comparator.comparingLong(Summary::updatedAt).reversed());
        return items;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    synchronized Chat create() throws IOException {
        return save(UUID.randomUUID(), "New chat", List.of());
    }

    @GetMapping("/{id}")
    synchronized Chat read(@PathVariable UUID id) throws IOException {
        Path file = root.resolve(id + ".json");
        if (!Files.isRegularFile(file)) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        return mapper.readValue(Files.readAllBytes(file), Chat.class);
    }

    private String validate(String value, int max) {
        if (value == null || value.isBlank() || value.strip().length() > max)
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        return value.strip();
    }

    @PutMapping("/{id}")
    synchronized Chat rename(@PathVariable UUID id, @RequestBody Rename request) throws IOException {
        return save(id, validate(request.title(), 100), read(id).turns());
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    synchronized void delete(@PathVariable UUID id) throws IOException {
        if (!Files.deleteIfExists(root.resolve(id + ".json")))
            throw new ResponseStatusException(HttpStatus.NOT_FOUND);
    }

    private String excerpt(String value) {
        int length = Math.min(350, value.codePointCount(0, value.length()));
        return value.substring(0, value.offsetByCodePoints(0, length));
    }

    @PostMapping("/{id}/messages")
    Chat send(@PathVariable UUID id, @RequestBody Message request) throws IOException, InterruptedException {
        String query = validate(request.query(), 2000);
        List<Turn> turns = read(id).turns();
        if (request.expectedTurns() != turns.size()) throw new ResponseStatusException(HttpStatus.CONFLICT);
        var payload = new HashMap<String, Object>();
        payload.put("query", query);
        String collection = request.collection();
        if (collection != null) payload.put("collection", collection);
        if (!turns.isEmpty()) {
            var recent = turns.subList(Math.max(0, turns.size() - 3), turns.size());
            payload.put("history", recent.stream().filter(t -> Objects.equals(t.collection(), collection)).map(turn -> Map.of(
                    "query", excerpt(turn.query()),
                    "answer", excerpt(Objects.toString(turn.result().answer(), "")))).toList());
        }
        byte[] response = rag.send(rag.request("/ask").timeout(Duration.ofSeconds(195))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofByteArray(mapper.writeValueAsBytes(payload))).build());
        Answer answer = mapper.readValue(response, Answer.class);
        // Do not hold a lock during model inference or resurrect a deleted chat.
        synchronized (this) {
            Chat current = read(id);
            if (current.turns().size() != turns.size()) throw new ResponseStatusException(HttpStatus.CONFLICT);
            String title = current.summary().title();
            if (turns.isEmpty() && title.equals("New chat"))
                title = query.substring(0, query.offsetByCodePoints(0, Math.min(60, query.codePointCount(0, query.length()))));
            var updated = new ArrayList<>(turns);
            updated.add(new Turn(query, answer, collection));
            return save(id, title, updated);
        }
    }
}
