"""Bounded, request-local retrieval observations. No model prompts or passage copies."""
import re

import memory
import ranking
import understanding


def assess(query, hits):
    terms = set(ranking.terms(query)) - {
        "explain", "compare", "describe", "give", "show", "me", "please", "difference", "between", "vs"}
    matched, headings = set(), set()
    support = {}
    for hit in hits:
        title = set(re.findall(r"[\w]+", hit.get("section", "").casefold()))
        body = set(re.findall(r"[\w]+", hit["text"].casefold()))
        headings.update(title & terms)
        matched.update((body | title) & terms)
        for term in body & terms:
            support.setdefault(term, set()).add(hit.get("documentId"))
    coverage = len(matched) / len(terms) if terms else 0
    parts = understanding.parts(query) or understanding.pair(query) or []
    missing = [p for p in parts if understanding.coverage(p, hits) < .5]
    cosine = max((h["score"] for h in hits), default=None)
    strong = any(ranking.evidence(query, h) in ("definition", "glossary", "exact identifier", "section outline")
                 for h in hits)
    if not hits or missing:
        level = "low"
    elif strong or (coverage >= .8 and cosine >= .5):
        level = "high"
    elif coverage >= .5 or cosine >= .4:
        level = "medium"
    else:
        level = "low"
    return dict(level=level, coverage=round(coverage, 3), bestCosine=cosine,
                headingTerms=sorted(headings), missingTerms=sorted(terms-matched),
                missingParts=missing, repeatedTerms=sorted(t for t, ids in support.items() if len(ids) > 1))


class Trace:
    def __init__(self, question):
        self.question = question
        self.attempts = []
        self.pool = []
        self.stage = "retrieval"
        self.plan = None

    def record(self, phrase, candidates, accepted):
        self.pool.extend(accepted)
        # Older follow-up searches append prior turns after a newline. Never repeat that history.
        label = phrase.split("\n", 1)[0][:240]
        self.attempts.append(dict(query=label, candidates=len(candidates), selected=len(accepted),
                                  **assess(self.question, accepted)))

    def result(self, response):
        answered = response["status"] == "answered"
        basis = response["sources"] if answered else self.pool
        summary = assess(self.question, basis)
        if response["status"] == "clarification_needed":
            outcome = "clarification"
        elif answered:
            outcome = "cited_answer"
        elif not self.pool:
            outcome = "no_eligible_passage" if any(a["candidates"] for a in self.attempts) else "no_results"
        elif summary["missingParts"]:
            outcome = "missing_parts"
        else:
            outcome = self.stage
        return dict(response, diagnostics=dict(**summary, outcome=outcome, attempts=self.attempts, plan=self.plan))


def run(engine, query, limit, history, collection, publish=None, enabled=False, search_budget=None):
    trace = Trace(query) if enabled else None
    options = {} if search_budget is None else {"search_budget": search_budget}
    result = engine.answer(query, limit, history, collection, publish, trace=trace, **options)
    if trace and result["status"] == "answered" and result.get("sources"):
        result = dict(result, memory=memory.snapshot(query, history, result["answer"]))
    return trace.result(result) if trace else result
