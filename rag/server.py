import json
import os
import runtime
from datetime import datetime, timezone
import re
import vectors
import answers
import diagnostics
import agent
import adaptive
import planned
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from parser import parse


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print(json.dumps(dict(time=datetime.now(timezone.utc).isoformat(), service="rag",
                              message=fmt % args)), flush=True)

    def log_request(self, code="-", size="-"):
        self.log_message("%s %s %s", self.command, self.path.split("?")[0], code)

    def parse_request(self):
        if not super().parse_request():
            return False
        if self.headers.get("Origin") is not None or self.headers.get("Sec-Fetch-Site") is not None:
            self.send_error(403)
            return False
        return True

    def reply(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def stream_answer(self, query, limit, history, collection, engine, enabled, budget):
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.end_headers()

        def publish(event):
            self.wfile.write((json.dumps(event) + "\n").encode())
            self.wfile.flush()

        try:
            publish(dict(type="retrieving"))
            answer = diagnostics.run(engine, query, limit, history, collection, publish, enabled, budget)
            publish(dict(type="result", result=answer))
        except (BrokenPipeError, ConnectionResetError):
            return
        except Exception as error:
            self.log_error("Stream failed (%s)", type(error).__name__)
            publish(dict(type="error"))

    def do_GET(self):
        match = re.fullmatch(r"/index/([a-f0-9-]{36})/([a-f0-9]{64})", self.path)
        if match:
            try:
                self.reply(200, vectors.status(*match.groups()))
            except Exception as error:
                self.log_error("Index status failed (%s)", type(error).__name__)
                self.reply(503, {"error": "Storage unavailable"})
        elif self.path == "/diagnostics":
            self.reply(200, runtime.diagnostics(vectors.MODEL))
        elif self.path == "/health":
            self.reply(200, {"status": "up"})
        else:
            self.send_error(404)

    def do_DELETE(self):
        match = re.fullmatch(r"/index/([a-f0-9-]{36})", self.path)
        if not match:
            self.send_error(404)
            return
        try:
            vectors.remove(match[1])
        except Exception as error:
            self.log_error("Vector removal failed (%s)", type(error).__name__)
            self.reply(503, {"error": "Storage unavailable"})
            return
        self.reply(200, {"removed": True})

    def do_POST(self):
        match = re.fullmatch(r"/index/([a-f0-9-]{36})", self.path)
        if not match and self.path not in ("/ask/stream", "/ask", "/search", "/parse/md", "/parse/txt", "/parse/pdf"):
            self.send_error(404)
            return
        length = self.headers.get("Content-Length", "")
        if not length.isdecimal() or len(length) > 8 or int(length) > (72 if match else 10) * 1024 * 1024:
            self.send_error(413)
            return
        if self.path in ("/search", "/ask", "/ask/stream") and int(length) > 131072:
            self.send_error(413)
            return
        data = self.rfile.read(int(length))
        if self.path in ("/search", "/ask", "/ask/stream"):
            try:
                payload = json.loads(data)
                query = payload["query"]
                mode = payload.get("mode", "classic")
                if mode not in ("classic", "agentic", "adaptive", "planned"):
                    raise ValueError("Unknown retrieval mode")
                engine = {"classic": answers, "agentic": agent, "adaptive": adaptive, "planned": planned}[mode]
                model = payload.get("chatModel")
                if model is not None and (model not in runtime.CHAT_CHOICES or self.path == "/search"):
                    raise ValueError()
                budget = payload.get("searchBudget")
                if budget is not None and (mode != "agentic" or type(budget) is not int or not 1 <= budget <= 6):
                    raise ValueError()
                collection = payload.get("collection")
                if collection is not None and (not isinstance(collection, str) or len(collection) > 80):
                    raise ValueError()
                history = payload.get("history", [])
                if not isinstance(history, list) or len(history) > 3 or any(
                        not isinstance(turn, dict) or not all(isinstance(turn.get(k), str)
                        for k in ("query", "answer")) for turn in history):
                    raise ValueError()
                if "memory" in payload:
                    history = payload["memory"]
                    if not isinstance(history, list) or len(history) > 16 or any(
                            not isinstance(e, dict) or not isinstance(e.get("topic"), str)
                            or not isinstance(e.get("code"), str) or not isinstance(e.get("items"), list)
                            or not all(isinstance(s, str) for s in e["items"]) for e in history):
                        raise ValueError()
                elif any("topic" in turn for turn in history):
                    raise ValueError()
                limit = payload.get("topK", 5)
                if (not isinstance(query, str) or not 1 <= len(query.strip()) <= 2000
                        or type(limit) is not int or not 1 <= limit <= 20):
                    raise ValueError()
            except (KeyError, TypeError, ValueError):
                self.reply(400, {"error": "Invalid query, mode, chatModel, searchBudget or topK"})
                return
            enabled = payload.get("diagnostics") is True
            with runtime.using_model(model):
                if self.path == "/ask/stream":
                    self.stream_answer(query.strip(), limit, history, collection, engine, enabled, budget)
                    return
                try:
                    if self.path == "/ask":
                        results = diagnostics.run(engine, query.strip(), limit, history, collection, enabled=enabled, search_budget=budget)
                    else:
                        results = vectors.search(query.strip(), limit, collection=collection, diagnostics=payload.get("diagnostics") is True)
                except Exception as error:
                    self.log_error("Search failed (%s)", type(error).__name__)
                    self.reply(503, {"error": "Search unavailable"})
                    return
                self.reply(200, results)
                return
        if match:
            try:
                result = vectors.index(match[1], data, require_source=True)
            except Exception as error:
                self.log_error("Indexing failed (%s)", type(error).__name__)
                self.reply(503, {"error": "Indexing unavailable"})
                return
            self.reply(200, result)
            return
        try:
            chunks = parse(data, self.path.split("/")[-1])
        except Exception as error:
            # PDF decoders raise a variety of exceptions for damaged input.
            self.log_error("Extraction failed (%s)", type(error).__name__)
            self.reply(422, {"error": "Could not extract readable text"})
            return
        self.reply(200, chunks)


if __name__ == "__main__":
    ThreadingHTTPServer((os.getenv("RAG_BIND", "127.0.0.1"), 8011), Handler).serve_forever()
