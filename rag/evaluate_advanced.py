"""Ablations on the existing study index. Only marker ranks, timings and counts leave the process."""
import argparse
import hashlib
import json
import re
import statistics
import sys
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

import evaluate_hierarchy
import evaluate_report
import evaluate_technical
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


def encoder():
    import numpy as np
    import onnxruntime as ort
    from tokenizers import Tokenizer

    for name, digest in {"int8.onnx": "3573b6b9593cb2f75987a31815d409ca3dd8808629118fd20451bb1a5d90cec7",
                         "tokenizer.json": "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66"}.items():
        if hashlib.sha256((Path("/model")/name).read_bytes()).hexdigest() != digest:
            raise ValueError("Unexpected model file: " + name)
    tokenizer = Tokenizer.from_file("/model/tokenizer.json")
    tokenizer.enable_truncation(max_length=512)
    tokenizer.enable_padding()
    options = ort.SessionOptions()
    options.intra_op_num_threads = 3
    model = ort.InferenceSession("/model/int8.onnx", options, providers=["CPUExecutionProvider"])

    def order(query, hits):
        scores = []
        for i in range(0, len(hits), 4):
            batch = tokenizer.encode_batch([(query, h["text"]) for h in hits[i:i+4]])
            inputs = {name: np.array([getattr(row, attr) for row in batch], dtype=np.int64)
                      for name, attr in (("input_ids", "ids"), ("attention_mask", "attention_mask"),
                                         ("token_type_ids", "type_ids"))}
            scores.extend(model.run(None, {x.name: inputs[x.name] for x in model.get_inputs()})[0].reshape(-1))
        return [h for _, h in sorted(zip(scores, hits), key=lambda p: p[0], reverse=True)]
    return order


def benchmark(collection, cross, only):
    configurations = {"baseline": set(), "auto": {"auto"}, "multi": {"multi"}, "documents": {"documents"},
                      "dedup": {"dedup"}, "combined": {"multi", "documents", "dedup"}}
    if cross:
        configurations["cross"] = set()
    runs = {}
    for name, stages in configurations.items():
        if only and name not in only:
            continue
        print("Evaluating", name, file=sys.stderr, flush=True)
        cases = []
        vectors.query_vector.cache_clear()
        with patch.object(rerank, "URL", "in-process" if name == "cross" else ""), \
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
