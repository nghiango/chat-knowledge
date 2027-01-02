"""Read-only API checks for the example Java study library. No chat turns are saved."""
import argparse
import json
import re
from urllib.request import Request, urlopen

CASES = {
    "¿Cuáles son los casos de uso de Redis?": ("1. database and api response caching", "11. nearby-location lookup"),
    "Redis use cases": ("1. database and api response caching", "11. nearby-location lookup"),
    "What are the Redis eviction policies?": ("| policy |", "noeviction", "allkeys-lru"),
    "What are the Spring transaction propagation types?": ("| propagation |", "requires_new", "required"),
    "What are the Java garbage collectors?": ("serial gc", "parallel gc", "g1 gc"),
    "What are Kafka delivery semantics?": ("at-most-once", "at-least-once"),
    "What are the different caching strategies?": ("cache-aside", "write-through"),
}


def faithful(answer, source):
    """Compare every extracted item in order, preserving numbers and table cells."""
    def content(text):
        return [re.sub(r"^#{1,6} +", "", line.strip()) for line in text.splitlines()[1:]
                if line.strip() and not line.startswith("*Page ")]
    return bool(content(answer)) and content(answer) == content(source)


def evaluate(api):
    failed = []
    for query, expected in CASES.items():
        for mode in ("classic", "agentic", "adaptive"):
            body = json.dumps(dict(query=query, mode=mode, topK=5)).encode()
            request = Request(api.rstrip("/") + "/ask", data=body, headers={"Content-Type": "application/json"})
            with urlopen(request, timeout=320) as response:
                result = json.load(response)
            source = next(iter(result.get("sources", [])), {})
            text = (result.get("answer") or "").casefold()
            ok = (source.get("section") and source.get("contextStart") is not None
                  and source.get("contextEnd", -1) >= source["contextStart"]
                  and faithful(result.get("answer") or "", source["text"])
                  and all(term in text and term in source["text"].casefold() for term in expected))
            print("PASS" if ok else "FAIL", mode, query, source.get("section"), flush=True)
            if not ok:
                failed.append((mode, query))
    return not failed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default="http://127.0.0.1:5173/api")
    raise SystemExit(0 if evaluate(parser.parse_args().api) else 1)
