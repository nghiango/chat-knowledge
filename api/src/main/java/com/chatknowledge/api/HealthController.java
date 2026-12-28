package com.chatknowledge.api;

import java.time.Duration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.ResponseEntity;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

@RestController
class HealthController {
    private final RestClient rag;

    HealthController(@Value("${RAG_URL:http://127.0.0.1:8011}") String url) {
        var factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(Duration.ofSeconds(2));
        factory.setReadTimeout(Duration.ofSeconds(5));
        rag = RestClient.builder().baseUrl(url).requestFactory(factory).build();
    }

    @GetMapping(value = "/api/diagnostics", produces = "application/json")
    ResponseEntity<String> diagnostics() {
        try {
            return ResponseEntity.ok(rag.get().uri("/diagnostics").retrieve().body(String.class));
        } catch (RestClientException unavailable) {
            return ResponseEntity.status(503).body("{\"ready\":false,\"python\":\"unavailable\"}");
        }
    }

    record PythonHealth(String status) {}
    record Health(String api, String python) {}

    @GetMapping("/api/health")
    ResponseEntity<Health> health() {
        try {
            var result = rag.get().uri("/health").retrieve().body(PythonHealth.class);
            if (result != null && "up".equals(result.status())) {
                return ResponseEntity.ok(new Health("up", "up"));
            }
        } catch (RestClientException unavailable) {
            // Return the same degraded status for network and response failures.
        }
        return ResponseEntity.status(503).body(new Health("up", "down"));
    }
}
