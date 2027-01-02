"""Ablations on the existing study index. Only marker ranks, timings and counts leave the process."""
import argparse
import json
import re
import statistics
import sys
from time import perf_counter
from unittest.mock import patch

import evaluate_hierarchy
import evaluate_report
import evaluate_technical
import passage
from semantic_rank import encoder
import rerank
import vectors

CASES = {"What is " + q + "?": (marker,) for q, marker in evaluate_technical.CASES.items()}
CASES.update(evaluate_technical.DEEP_CASES)
CASES.update(evaluate_technical.AGENT_CASES)
CASES.update({q: tuple(map(re.escape, values)) for q, values in evaluate_hierarchy.CASES.items()})
CASES.update({
    "JMM visibility": ("visibility|visible", "memory"),
    "JVM bytecode execution": ("bytecode", "execut|interpreter"),
    "Kafka retries and deduplication": ("sequence", "producer id|pid"),
    "PECS wildcard bounds": ("extends", "super"),
    "Redis TTL expiry": ("expir", "ttl"),
    "How do I prevent stale reads in Java?": ("visib|happens.before", "thread"),
    "Spring DI benefits": ("dependency injection|inversion of control",),
    "When is a Java object eligible for GC?": ("unreachable|no longer reachable",),
    "Redis rate limiting": ("quota|rate limit", "redis"),
    "Kafka ISR": ("replica", "sync"),
    "What does CAS do in concurrency?": ("compare.and.(set|swap)",),
    "When should I pick ArrayList over LinkedList?": ("arraylist", "linkedlist"),
})


def benchmark(collection, cross, only):
    configurations = {"baseline": set(), "auto": {"auto"}, "multi": {"multi"}, "documents": {"documents"},
                      "dedup": {"dedup"}, "combined": {"multi", "documents", "dedup"}}
    if only and "legacy" in only:
        configurations["legacy"] = {"auto"}
    if cross:
        configurations["cross"] = set()
    runs = {}
    for name, stages in configurations.items():
        if only and name not in only:
            continue
        print("Evaluating", name, file=sys.stderr, flush=True)
        cases = []
        vectors.query_vector.cache_clear()
        with patch.object(passage, "ENABLED", name != "legacy" and passage.ENABLED), \
             patch.object(rerank, "URL", "in-process" if name == "cross" else ""), \
             patch.object(rerank, "order", encoder() if name == "cross" else rerank.order):
            for question, patterns in CASES.items():
                start = perf_counter()
                hits = vectors.search(question, 10, collection=collection, stages=stages)
                elapsed = round((perf_counter()-start)*1000, 1)
                rank = next((i for i, hit in enumerate(hits, 1)
                             if all(re.search(p, hit["text"], re.I) for p in patterns)), None)
                cases.append(dict(question=question, rank=rank, ms=elapsed))
        metrics = evaluate_report.retrieval_metrics([r["rank"] for r in cases])
        runs[name] = dict(metrics=metrics, medianMs=statistics.median(r["ms"] for r in cases), cases=cases)
        print(name, metrics, runs[name]["medianMs"], file=sys.stderr, flush=True)
    return dict(model=vectors.MODEL, questions=len(CASES), runs=runs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cross", action="store_true")
    parser.add_argument("--collection")
    parser.add_argument("--only", nargs="+")
    args = parser.parse_args()
    print(json.dumps(benchmark(args.collection, args.cross, args.only), indent=2))
