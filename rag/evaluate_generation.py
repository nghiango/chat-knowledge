"""Isolate generation by giving every model one attempt on identical Markdown evidence."""
import json
import statistics
import sys
from time import perf_counter
from urllib.error import URLError

import answers
import evaluate_markdown as bench
import grounding
import ranking
import runtime
import vectors


def trial(question, patterns, context, docs):
    started = perf_counter()
    result = None
    reason = "empty_context"
    if context:
        for attempt in range(2):
            try:
                draft = answers.generate(question, context, None)
                break
            except json.JSONDecodeError:
                return dict(status="invalid_json", passed=False, ms=round((perf_counter()-started)*1000))
            except (TimeoutError, URLError) as error:
                if attempt or not isinstance(getattr(error, "reason", error), TimeoutError):
                    raise
        result = answers.verify(draft, context)
        reason = "declined" if isinstance(draft, dict) and draft.get("supported") is False else "verification"
        if result:
            result = grounding.validate(question, result)
            reason = "grounding"
    elapsed = round((perf_counter()-started)*1000)
    if not result:
        return dict(status=reason, passed=not patterns and reason == "declined", ms=elapsed)
    return dict(bench.grade(result, patterns, docs), ms=elapsed)


def compare():
    installed = runtime.diagnostics(vectors.MODEL).get("chatChoices", [])
    missing = set(runtime.CHAT_CHOICES) - set(installed)
    if missing:
        raise ValueError("Missing local models: " + ", ".join(sorted(missing)))
    with bench.snapshot() as docs:
        samples = []
        for topic, cases in bench.CASES.items():
            probe, sentinel = bench.UNKNOWN[topic]
            for q, *patterns in cases + [(probe,)]:
                if not patterns and any(sentinel.casefold() in doc.text.casefold() for _, doc in docs.values()):
                    raise ValueError("Probe exists in this library: " + sentinel)
                _, phrase, _, _, _ = answers.prepare(q, None)
                hits = [h for h in vectors.search(phrase, 5)
                        if ranking.evidence(q, h) in ranking.ACCEPTED]
                samples.append((q, patterns, answers.bounded(hits, q)))
        runs = {}
        for model in runtime.CHAT_CHOICES:
            rows = []
            with runtime.using_model(model):
                for q, patterns, context in samples:
                    row = trial(q, patterns, context, docs)
                    rows.append(dict(question=q, probe=not patterns, passages=len(context), **row))
                    print(model, len(rows), row["status"], row["passed"], row["ms"], file=sys.stderr, flush=True)
            runs[model] = dict(passed=sum(r["passed"] for r in rows if not r["probe"]),
                               correctDeclines=sum(r["passed"] for r in rows if r["probe"]),
                               medianMs=statistics.median(r["ms"] for r in rows), cases=rows)
    return dict(embedding=vectors.MODEL, documents=len(docs), runs=runs)


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
