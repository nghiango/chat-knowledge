"""Compare full Adaptive pipelines on the same current Markdown snapshot."""
import json
from collections import Counter
from statistics import median
import sys

import adaptive
import evaluate_markdown as bench
import runtime
import vectors

MODELS = ("qwen3:4b", "qwen2.5:1.5b")


def summarize(rows):
    known = [row for row in rows if not row["probe"]]
    probes = [row for row in rows if row["probe"]]
    return dict(study=len(known), passed=sum(r["passed"] for r in known),
                falseAbstentions=sum(r["status"] == "insufficient_evidence" for r in known),
                probes=len(probes), correctAbstentions=sum(r["passed"] for r in probes),
                invalidCitations=sum(len(r["invalidCitations"]) for r in rows),
                medianMs=median(r["ms"] for r in rows),
                routes=dict(Counter(r["routing"]["route"] for r in rows)))


def compare(*, capture=None):
    installed = runtime.diagnostics(vectors.MODEL).get("chatChoices", [])
    if set(MODELS) - set(installed):
        raise ValueError("Install both local models before the Adaptive comparison")
    with bench.snapshot() as docs:
        samples = []
        skipped = []
        for topic, cases in bench.CASES.items():
            negative, sentinel = bench.UNKNOWN[topic]
            for q, *patterns in cases + [(negative,)]:
                if patterns:
                    available = any(len(bench.matches(d.text, patterns)) == len(patterns) for _, d in docs.values())
                else:
                    available = not any(sentinel.casefold() in d.text.casefold() for _, d in docs.values())
                if available:
                    samples.append((topic, q, patterns))
                else:
                    skipped.append(q)
        if not samples:
            raise ValueError("No applicable questions")
        runs = {}
        for model in MODELS:
            rows = []
            vectors.query_vector.cache_clear()
            with runtime.using_model(model):
                for topic, q, patterns in samples:
                    row = bench.run_mode(adaptive, q, patterns, docs, capture=capture)
                    rows.append(dict(question=q, topic=topic, probe=not patterns, **row))
                    print(model, len(rows), topic, row["routing"], row["passed"], row["ms"],
                          file=sys.stderr, flush=True)
            runs[model] = dict(metrics=summarize(rows), cases=rows)
            print(model, runs[model]["metrics"], file=sys.stderr, flush=True)
    return dict(embedding=vectors.MODEL, documents=len(docs), skipped=skipped, runs=runs)


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
