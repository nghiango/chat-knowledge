"""Local regression report. The ranking corpus lives in a temporary index."""
import json
import tempfile
from pathlib import Path
from statistics import mean, median
from time import perf_counter
from unittest.mock import patch

import agent
import answers
import diagnostics
import evaluate
import evaluate_answers
import runtime
import vectors

# all-minilm v1.8 on evaluate.CASES, before adding diagnostics.
BASELINE = {"top1": .95, "recall5": 1., "recall10": 1., "mrr": .975}


def retrieval_metrics(ranks):
    return dict(top1=mean(r == 1 for r in ranks),
                recall5=mean(bool(r and r <= 5) for r in ranks),
                recall10=mean(bool(r and r <= 10) for r in ranks),
                mrr=mean(1 / r if r else 0 for r in ranks))


def retrieval(hybrid):
    vectors.query_vector.cache_clear()
    rows = []
    for query, target in evaluate.CASES:
        start = perf_counter()
        hits = vectors.search(query, len(evaluate.DOCUMENTS), hybrid=hybrid)
        rank = next((i for i, h in enumerate(hits, 1) if h["documentId"] == target), None)
        rows.append(dict(question=query, expected=target, rank=rank,
                         ms=round((perf_counter()-start)*1000, 2)))
    return dict(metrics=retrieval_metrics([r["rank"] for r in rows]),
                medianMs=median(r["ms"] for r in rows), cases=rows)


def grade(result, facts, reference):
    text = (result["answer"] or "").casefold()
    if not facts:
        return dict(abstained=result["status"] == "insufficient_evidence" and not text and not result["sources"])
    # These are explicit fixture checks. They cannot verify arbitrary additional claims.
    relevant = result["status"] == "answered" and any(f in text for f in facts)
    cited = bool(result["sources"]) and all(s["documentId"] == reference["documentId"]
                                           and s["text"] == reference["text"] for s in result["sources"])
    return dict(expectedFact=relevant, expectedCitation=cited, citedFact=relevant and cited)


def answer_checks(engine):
    reference = dict(text=evaluate_answers.PASSAGE, documentId="fixture", filename="library.txt",
                     chunkIndex=0, score=1., page=None)
    cases = []
    # Fixed passages isolate generation and abstention from ranking changes.
    with patch.object(vectors, "search", return_value=[reference]):
        for question, facts in evaluate_answers.CASES:
            result = diagnostics.run(engine, question, 1, None, None, enabled=True)
            cases.append(dict(question=question, status=result["status"], answer=result["answer"],
                              checks=grade(result, facts, reference), diagnostics=result["diagnostics"]))
    rates = {name: mean(c["checks"][name] for c in cases if name in c["checks"])
             for name in ("expectedFact", "expectedCitation", "citedFact", "abstained")}
    return dict(metrics=rates, cases=cases)


def report():
    with tempfile.TemporaryDirectory() as tmp, patch.object(vectors, "ROOT", Path(tmp)):
        evaluate.build_fixtures()
        ranking = {"cosine": retrieval(False), "hybrid": retrieval(True)}
    answers_by_mode = {"classic": answer_checks(answers), "agentic": answer_checks(agent)}
    metrics = ranking["hybrid"]["metrics"]
    baseline = BASELINE if vectors.MODEL == "all-minilm" else {}
    changes = {k: round(metrics[k]-v, 5) for k, v in baseline.items()}
    failures = [k for k, delta in changes.items() if delta < 0]
    failures += [f"{mode}: {row['question']}" for mode, result in answers_by_mode.items()
                 for row in result["cases"] if not all(row["checks"].values())]
    return dict(embedding=vectors.MODEL, generation=runtime.CHAT_MODEL, retrieval=ranking,
                baseline=baseline, hybridDelta=changes, answerFixtures=answers_by_mode, failures=failures)


if __name__ == "__main__":
    output = report()
    print(json.dumps(output, indent=2, ensure_ascii=False))
    raise SystemExit(bool(output["failures"]))
