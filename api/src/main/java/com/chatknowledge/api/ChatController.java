package com.chatknowledge.api;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ConcurrentHashMap;
import jakarta.servlet.http.HttpServletResponse;
import java.net.http.HttpRequest;
import java.nio.file.*;
import java.time.Duration;
import java.util.*;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import tools.jackson.databind.ObjectMapper;

@RestController
@RequestMapping("/api/chats")
class ChatController {
    record Summary(UUID id, String title, long updatedAt) {}
    record Source(String documentId, String filename, String relativeFolder, int chunkIndex, Integer page,
                  String section, Integer contextStart, Integer contextEnd, String text, double score) {}
    record Answer(String status, String answer, List<Source> sources, String mode, Integer searches, Map<String, Object> diagnostics,
                  Memory memory, Verification verification) {}
    record Claim(String text, List<Integer> citations, String method) {}
    record Statement(String documentId, String filename, String text) {}
    record Verification(List<Claim> claims, int removed, List<String> missing, boolean partial,
                        List<List<Statement>> conflicts) {}
    record Memory(String topic, String intent, List<String> entities, List<String> items, String code) {}
    record Turn(String query, Answer result, String collection, Map<String,String> revisions) {}
    record Prepared(HttpRequest http, int start) {}
    record Chat(Summary summary, List<Turn> turns, Map<String,Integer> resets) {
        Chat {
            if (resets == null) resets = Map.of();
        }
        int start(String collection) { return resets.getOrDefault(key(collection), 0); }
    }
    private static String key(String collection) { return collection == null ? "*" : ":" + collection; }
    record Rename(String title) {}
    record Message(String query, int expectedTurns, String collection, String mode, Integer searchBudget, String chatModel) {}

    private final Path root;
    private final ObjectMapper mapper;
    private final RagClient rag;

    ChatController(@Value("${documents.root}") Path documents, ObjectMapper mapper, RagClient rag) {
        root = documents.resolve("chats");
        this.mapper = mapper;
        this.rag = rag;
    }

    private Chat save(UUID id, String title, List<Turn> turns, Map<String,Integer> resets) throws IOException {
        Files.createDirectories(root);
        Chat chat = new Chat(new Summary(id, title, System.currentTimeMillis()), turns, resets);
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
        return save(UUID.randomUUID(), "New chat", List.of(), Map.of());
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
        Chat chat = read(id);
        return save(id, validate(request.title(), 100), chat.turns(), chat.resets());
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    synchronized void delete(@PathVariable UUID id) throws IOException {
        if (!Files.deleteIfExists(root.resolve(id + ".json")))
            throw new ResponseStatusException(HttpStatus.NOT_FOUND);
    }

    private String revision(String id, String scope) {
        try {
            Path dir = root.getParent().resolve(UUID.fromString(id).toString());
            String collection = Files.exists(dir.resolve("collection")) ? Files.readString(dir.resolve("collection")) : "";
            if (scope != null && !scope.equals(collection)) return "";
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            digest.update(collection.getBytes(StandardCharsets.UTF_8));
            for (String file : List.of("content", "chunks.json")) {
                try (var input = Files.newInputStream(dir.resolve(file))) {
                    digest.update((byte) 0);
                    input.transferTo(new java.security.DigestOutputStream(OutputStream.nullOutputStream(), digest));
                }
            }
            return HexFormat.of().formatHex(digest.digest());
        } catch (IOException | IllegalArgumentException e) {
            return "";
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    private List<Memory> memories(Chat chat, String scope) {
        var result = new LinkedList<Memory>();
        var cache = new HashMap<String,String>();
        for (int i = chat.turns().size()-1; i >= chat.start(scope) && result.size() < 16; i--) {
            Turn turn = chat.turns().get(i);
            if (!Objects.equals(scope, turn.collection()) || turn.result().memory() == null
                    || turn.revisions() == null || turn.revisions().isEmpty()) continue;
            if (turn.revisions().entrySet().stream().allMatch(e -> !e.getValue().isEmpty() &&
                    e.getValue().equals(cache.computeIfAbsent(e.getKey(), id -> revision(id, scope)))))
                result.addFirst(turn.result().memory());
        }
        return result;
    }

    @GetMapping("/{id}/memory")
    List<Memory> inspect(@PathVariable UUID id, @RequestParam(required=false) String collection) throws IOException {
        return memories(read(id), collection);
    }

    @DeleteMapping("/{id}/memory")
    synchronized Chat reset(@PathVariable UUID id, @RequestParam(required=false) String collection) throws IOException {
        Chat chat = read(id);
        var resets = new HashMap<>(chat.resets());
        resets.put(key(collection), chat.turns().size());
        return save(id, chat.summary().title(), chat.turns(), resets);
    }

    @PostMapping("/{id}/messages")
    Chat send(@PathVariable UUID id, @RequestBody Message request) throws IOException, InterruptedException {
        Prepared prepared = prepare(id, request, "/ask");
        byte[] response = rag.send(prepared.http());
        return commit(id, request, prepared.start(), mapper.readValue(response, Answer.class));
    }

    private Prepared prepare(UUID id, Message request, String endpoint) throws IOException {
        String query = validate(request.query(), 2000);
        Chat chat = read(id);
        List<Turn> turns = chat.turns();
        if (request.expectedTurns() != turns.size()) throw new ResponseStatusException(HttpStatus.CONFLICT);
        var payload = new HashMap<String, Object>();
        payload.put("query", query);
        payload.put("diagnostics", true);
        if (request.chatModel() != null) payload.put("chatModel", request.chatModel());
        if (request.searchBudget() != null) {
            if (!"agentic".equals(request.mode()) || request.searchBudget() < 1 || request.searchBudget() > 6)
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
            payload.put("searchBudget", request.searchBudget());
        }
        if (request.mode() != null) {
            if (!Set.of("classic", "agentic", "adaptive", "planned").contains(request.mode()))
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
            payload.put("mode", request.mode());
        }
        String collection = request.collection();
        if (collection != null) payload.put("collection", collection);
        var memory = memories(chat, collection);
        payload.put("memory", memory);
        while (!memory.isEmpty() && mapper.writeValueAsBytes(payload).length > 120000)
            memory.removeFirst();
        return new Prepared(rag.request(endpoint).timeout(Duration.ofSeconds(195))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofByteArray(mapper.writeValueAsBytes(payload))).build(), chat.start(collection));
    }

    private final Map<UUID, InputStream> active = new ConcurrentHashMap<>();

    @DeleteMapping("/{id}/generation")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    synchronized void stop(@PathVariable UUID id) throws IOException {
        var input = active.remove(id);
        if (input == null) throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        input.close();
    }

    private void emit(OutputStream out, Object event) throws IOException {
        out.write(mapper.writeValueAsBytes(event));
        out.write('\n');
        out.flush();
    }

    @PostMapping(value="/{id}/messages/stream", produces="application/x-ndjson")
    void stream(@PathVariable UUID id, @RequestBody Message request, HttpServletResponse response)
            throws IOException, InterruptedException {
        var upstream = prepare(id, request, "/ask/stream");
        try (var input = rag.stream(upstream.http())) {
            if (active.putIfAbsent(id, input) != null)
                throw new ResponseStatusException(HttpStatus.CONFLICT);
            response.setContentType("application/x-ndjson");
            var out = response.getOutputStream();
            try {
                var reader = new BufferedReader(new InputStreamReader(input, StandardCharsets.UTF_8));
                String line;
                while ((line = reader.readLine()) != null) {
                    var event = mapper.readTree(line);
                    if ("result".equals(event.path("type").asString())) {
                        var answer = mapper.treeToValue(event.get("result"), Answer.class);
                        Chat saved;
                        synchronized (this) {
                            if (!active.remove(id, input)) return;
                            saved = commit(id, request, upstream.start(), answer);
                        }
                        emit(out, Map.of("type", "complete", "chat", saved));
                        return;
                    }
                    emit(out, event);
                }
            } catch (IOException | ResponseStatusException failure) {
                if (active.get(id) == input) emit(out, Map.of("type", "error"));
            } finally {
                active.remove(id, input);
            }
        }
    }

    private Chat commit(UUID id, Message request, int start, Answer answer) throws IOException {
        String query = request.query().strip();
        String collection = request.collection();
        // Do not hold a lock during model inference or resurrect a deleted chat.
        synchronized (this) {
            Chat current = read(id);
            if (current.start(collection) != start || current.turns().size() != request.expectedTurns()) throw new ResponseStatusException(HttpStatus.CONFLICT);
            String title = current.summary().title();
            if (current.turns().isEmpty() && title.equals("New chat"))
                title = query.substring(0, query.offsetByCodePoints(0, Math.min(60, query.codePointCount(0, query.length()))));
            var updated = new ArrayList<>(current.turns());
            var revisions = new HashMap<String,String>();
            if (answer.memory() != null)
                for (Source source : answer.sources())
                    revisions.computeIfAbsent(source.documentId(), doc -> revision(doc, collection));
            updated.add(new Turn(query, answer, collection, revisions));
            return save(id, title, updated, current.resets());
        }
    }
}
