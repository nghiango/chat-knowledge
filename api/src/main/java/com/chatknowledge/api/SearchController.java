package com.chatknowledge.api;

import java.net.http.HttpRequest;
import java.time.Duration;

import org.springframework.web.bind.annotation.*;

@RestController
class SearchController {
    private final RagClient rag;

    SearchController(RagClient rag) {
        this.rag = rag;
    }

    @PostMapping(value = "/api/ask", consumes = "application/json", produces = "application/json")
    byte[] ask(@RequestBody byte[] body) throws InterruptedException {
        return rag.send(rag.request("/ask")
                .header("Content-Type", "application/json")
                .timeout(Duration.ofSeconds(195))
                .POST(HttpRequest.BodyPublishers.ofByteArray(body)).build());
    }

    @PostMapping(value = "/api/search", consumes = "application/json", produces = "application/json")
    byte[] search(@RequestBody byte[] body) throws InterruptedException {
        return rag.send(rag.request("/search")
                .header("Content-Type", "application/json")
                .timeout(Duration.ofSeconds(75))
                .POST(HttpRequest.BodyPublishers.ofByteArray(body)).build());
    }
}
