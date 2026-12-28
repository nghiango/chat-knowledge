package com.chatknowledge.api;

import java.io.IOException;
import java.net.URI;
import java.net.http.*;
import java.time.Duration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;

@Component
class RagClient {
    private final String ragUrl;
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2)).build();

    RagClient(@Value("${RAG_URL:http://127.0.0.1:8011}") String ragUrl) {
        this.ragUrl = ragUrl;
    }

    HttpRequest.Builder request(String path) {
        return HttpRequest.newBuilder(URI.create(ragUrl + path));
    }

    java.io.InputStream stream(HttpRequest request) throws IOException, InterruptedException {
        var response = client.send(request, HttpResponse.BodyHandlers.ofInputStream());
        if (response.statusCode() == 200) return response.body();
        response.body().close();
        throw new ResponseStatusException(HttpStatus.valueOf(response.statusCode()));
    }

    byte[] send(HttpRequest request) throws InterruptedException {
        HttpResponse<byte[]> response;
        try {
            response = client.send(request, HttpResponse.BodyHandlers.ofByteArray());
        } catch (IOException unavailable) {
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE);
        }
        if (response.statusCode() == 400 || response.statusCode() == 413 ||
                response.statusCode() == 503 || response.statusCode() == 422) {
            throw new ResponseStatusException(HttpStatus.valueOf(response.statusCode()));
        }
        if (response.statusCode() != 200) {
            throw new ResponseStatusException(HttpStatus.BAD_GATEWAY);
        }
        return response.body();
    }
}
