"""Offline Adaptive evaluation. Only scores and opaque case IDs leave the snapshot."""
import argparse
import hashlib
import json
import sys
from time import perf_counter
from unittest.mock import patch
from urllib.error import URLError

import planned
import diagnostics
import evaluate_markdown as bench
from evaluate_semantic import JUDGE
import runtime
import semantic_review
import study_cases
import vectors


class Trace(diagnostics.Trace):
    def __init__(self, question):
        super().__init__(question)
        self.candidates = []

    def record(self, phrase, candidates, accepted):
        self.candidates.extend(candidates)
        super().record(phrase, candidates, accepted)


def distinct(groups):
    return any(a != b for a in groups[0] for b in groups[1])


def inventory(case, texts, docs):
    a, b = case["markers"]
    if case["kind"] == "multi-document":
        return "distributed" if distinct([{k for k, text in texts.items() if m in text}
                                          for m in (a, b)]) else "absent"
    state = "absent"
    for key, text in texts.items():
        if a not in text or b not in text:
            continue
        state = "split"
        doc = docs[key][1]
        for start, end in zip(doc.offsets, doc.ends):
            chunk = doc.text[start:end].lower()
            if a in chunk and b in chunk:
                return "together"
    return state


def recall(case, hits):
    groups = [{hit.get("documentId") for hit in hits if m in hit["text"].lower()}
              for m in case["markers"]]
    if case["kind"] == "multi-document" and all(groups) and not distinct(groups):
        return 0.5
    return sum(map(bool, groups))/2


def generate(case, docs, engine=planned):
    q = case["question"]
    start = perf_counter()
    for attempt in range(2):
        trace = Trace(q)
        try:
            result = engine.answer(q, 5, trace=trace)
            break
        except (TimeoutError, URLError):
            if attempt:
                return dict(status="error", ms=round(1000*(perf_counter()-start))), None
    sources = result["sources"]
    row = dict(firstRecall=recall(case, trace.candidates[:5]),
               topRecall=recall(case, trace.candidates[:1]),
               status=result["status"], ms=round(1000*(perf_counter()-start)), retried=bool(attempt),
               retrieved=recall(case, trace.candidates), eligible=recall(case, trace.pool),
               cited=recall(case, sources), citations=len(sources),
               valid=sum(bench.valid(hit, docs) for hit in sources),
               documents=len({s["documentId"] for s in sources}),
               events=[s["event"] for s in trace.steps])
    return row, (result, trace.pool)


def grade(case, row, result, pool):
    question = case["question"]
    inputs = dict(question=question, invalidCitations=row["valid"] != row["citations"],
                  probe=False, passed=True)
    with patch.dict(semantic_review.RUBRICS, {question: case["facts"]}):
        review = semantic_review.review(inputs, result, pool)
    claims = review["claims"]
    enough = case["kind"] != "multi-document" or row["documents"] >= 2
    row.update(outcome=review["outcome"], passed=review["passed"] and enough,
               facts=review.get("requirements"), complete=review["complete"],
               claims=len(claims), supported=sum(c["verdict"] == "supported" for c in claims),
               contradicted=sum(c["verdict"] == "contradicted" for c in claims))
    if review["passed"] and not enough:
        row["outcome"] = "single document"


def run(split, model, engine=planned, measure=None):
    if model == JUDGE or {model, JUDGE} - set(runtime.diagnostics(vectors.MODEL)["chatChoices"]):
        raise ValueError("Install the selected answer model and distinct qwen3:8b reviewer")
    bank = list(study_cases.cases())
    rows, pending = [], []
    with bench.snapshot() as docs, runtime.using_model(model):
        texts = {key: doc.text.lower() for key, (_, doc) in docs.items()}
        digest = hashlib.sha256()
        for key in sorted(docs):
            for name in ("name", "relativeFolder", "chunks.json"):
                path = vectors.ROOT/key/name
                digest.update(hashlib.sha256(path.read_bytes() if path.exists() else b"").digest())
        vectors.query_vector.cache_clear()
        for case in bank:
            if split not in ("all", case["split"]):
                continue
            state = inventory(case, texts, docs)
            row = {k: case[k] for k in ("id", "topic", "kind", "split")}
            row.update(layout=state, status="skipped")
            rows.append(row)
            if state == "absent":
                continue
            scores, payload = generate(case, docs, engine)
            row.update(scores)
            if measure:
                row["replay"] = measure(case)
            if payload:
                pending.append((case, row, payload))
            print("generated", len(rows), row["id"], row["status"], row["ms"], file=sys.stderr, flush=True)
    with runtime.using_model(JUDGE):
        for i, (case, row, payload) in enumerate(pending, 1):
            grade(case, row, *payload)
            print("reviewed", i, row["id"], row["outcome"], file=sys.stderr, flush=True)
    return dict(schema=1, bank=hashlib.sha256(json.dumps(bank, sort_keys=True).encode()).hexdigest(),
                corpus=digest.hexdigest(), documents=len(docs), embedding=vectors.MODEL,
                model=model, judge=JUDGE, split=split, cases=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["development", "holdout", "all"], default="development")
    parser.add_argument("--model", choices=runtime.CHAT_CHOICES, default=runtime.CHAT_MODEL)
    args = parser.parse_args()
    print(json.dumps(run(args.split, args.model), indent=2))
