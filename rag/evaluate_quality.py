"""End-to-end, closed-world checks on synthetic service documentation."""
import argparse
import json
from pathlib import Path
import re
import sys
import tempfile
from unittest.mock import patch

import adaptive
import agent
import answers
import evaluate
import runtime
import vectors

# One independently citable fact per document. Similar services are deliberate distractors.
FACTS = {
    "cache": ("Larch cache entries expire after 37 minutes.", r"37\s*(?:minutes?|mins?)"),
    "other-cache": ("Cedar cache entries expire after 82 minutes.", r"82\s*(?:minutes?|mins?)"),
    "retention": ("Larch audit logs are retained for 43 days.", r"43\s*days?"),
    "batch": ("The Finch importer accepts batches of up to 240 rows.", r"240\s*rows?"),
    "format": ("The Finch importer accepts TSV files.", r"tsv|tab.separated values"),
    "other-format": ("The Wren importer accepts JSON files.", r"json"),
    "worker": ("The Heron worker retries failed jobs 6 times.", r"(?:6|six)\s*(?:times?|retries|attempts?)"),
    "delay": ("The Heron worker waits 19 seconds between retries.", r"19\s*(?:seconds?|secs?)"),
    "queue": ("The Heron worker consumes messages from the amber queue.", r"amber"),
}
CASES = [
    ("How long do Larch cache entries last?", ["cache"]),
    ("When do Cedar cache entries expire?", ["other-cache"]),
    ("How long does Larch keep its audit logs?", ["retention"]),
    ("How many rows fit in one Finch import batch?", ["batch"]),
    ("What file format does the Finch importer accept?", ["format"]),
    ("Which queue supplies messages to the Heron worker?", ["queue"]),
    ("What is the retry delay for the Heron worker?", ["delay"]),
    ("How many times does the Heron worker retry failed jobs?", ["worker"]),
    ("What file format and maximum batch size does the Finch importer accept?", ["format", "batch"]),
    ("How many times does the Heron worker retry and how long does it wait between retries?", ["worker", "delay"]),
    ("What is the maximum batch size of the Wren importer?", []),
    ("How long does Cedar retain audit logs?", []),
    ("Who owns the Heron worker?", []),
    ("What port does the Larch cache listen on?", []),
]


def normalize(text):
    return re.sub(r"\[\d+\]|[*`_]", "", text.lower())


def contains(text, key):
    return re.search(r"\b(?:" + FACTS[key][1] + r")\b", text)


def grade(result, expected):
    text = (result["answer"] or "").strip()
    clean = normalize(text)
    sources = result["sources"]
    claims = result.get("verification", {}).get("claims")
    found = {key for key in FACTS if contains(clean, key)}
    reference = " ".join(FACTS[key][0] for key in expected).lower()
    flags = []
    if not expected and text:
        flags.append("answer-without-evidence")
    if re.search(r"\b(?:never|not|no|cannot|instead)\b|n't\b", clean):
        flags.append("possible-negation")
    services = set(re.findall(r"\b(?:cedar|larch|finch|wren|heron)\b", clean))
    if expected and any(name not in reference for name in services):
        flags.append("unexpected-service")
    # Reject ambiguous attribution before awarding any fact credit.
    correct = set(expected) & found if not flags else set()
    related = {key for key in found if any(
        name in reference and name in FACTS[key][0].lower()
        for name in ("cedar", "larch", "finch", "wren", "heron"))}
    cited = set()
    invalid = []
    for i, source in enumerate(sources, 1):
        key = source.get("documentId")
        if (key in related and not flags and type(source.get("chunkIndex")) is int
                and source["chunkIndex"] == 0 and source.get("text") == FACTS[key][0]
                and source.get("filename") == key + ".txt"
                and (claims is None or any(contains(normalize(c["text"]), key)
                     and any(type(n) is int and n == i for n in c["citations"]) for c in claims))):
            cited.add(key)
        else:
            invalid.append(i)
    # Unexpected values are signals for review, not a general entailment test.
    extras = cited - correct
    remainder = clean
    for key in found:
        remainder = re.sub(r"\b(?:" + FACTS[key][1] + r")\b", "", remainder)
    flags.extend("unexpected-fact:" + key for key in sorted(found - correct - extras))
    if re.search(r"\b\d+\b", remainder):
        flags.append("unexpected-number")
    abstained = result["status"] == "insufficient_evidence" and not text and not sources
    passed = (result["status"] == "answered" and set(expected) <= cited and not invalid
              and not flags) if expected else abstained
    return dict(citationScope="claim" if claims is not None else "answer", passed=passed, abstained=abstained,
                matched=sorted(correct), extraFacts=sorted(extras),
                missing=sorted(set(expected)-correct), supported=sorted(cited & correct),
                invalidCitations=invalid, flags=flags)


def summarize(rows):
    known = [r for r in rows if r["expected"]]
    unknown = [r for r in rows if not r["expected"]]
    total = sum(len(r["expected"]) for r in known)
    citations = sum(len(r["citations"]) for r in rows)
    invalid = sum(len(r["invalidCitations"]) for r in rows)
    matched = sum(len(r["matched"]) for r in known)
    supported = sum(len(r["supported"]) for r in known)
    return dict(completeness=matched/total if total else None,
                citationPrecision=(citations-invalid)/citations if citations else None,
                supportedCoverage=supported/total if total else None,
                passed=sum(r["passed"] for r in rows), cases=len(rows),
                expectedFacts=total, matchedFacts=matched,
                supportedFacts=supported,
                citations=citations, validCitations=citations-invalid,
                flaggedAnswers=sum(bool(r["flags"]) for r in rows),
                correctAbstentions=sum(r["abstained"] for r in unknown), unanswerable=len(unknown),
                falseAbstentions=sum(r["abstained"] for r in known))


def report():
    modes = {}
    documents = {key: fact[0] for key, fact in FACTS.items()}
    with tempfile.TemporaryDirectory() as tmp, patch.object(vectors, "ROOT", Path(tmp)), \
            patch.object(evaluate, "DOCUMENTS", documents):
        evaluate.build_fixtures()
        for name, engine in (("classic", answers), ("agentic", agent), ("adaptive", adaptive)):
            rows = []
            for question, expected in CASES:
                result = engine.answer(question, 5)
                checks = grade(result, expected)
                rows.append(dict(question=question, expected=expected, status=result["status"],
                                 answer=result["answer"], citations=[s["documentId"] for s in result["sources"]],
                                 **checks))
                print(name, "PASS" if checks["passed"] else "REVIEW", question, file=sys.stderr, flush=True)
            modes[name] = dict(metrics=summarize(rows), cases=rows)
            print(name, modes[name]["metrics"], file=sys.stderr)
    return dict(embedding=vectors.MODEL, generation=runtime.chat_model(), documents=documents, modes=modes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strict", action="store_true", help="Exit 1 if any case needs review")
    args = parser.parse_args()
    output = report()
    print(json.dumps(output, indent=2))
    if args.strict and any(not row["passed"] for mode in output["modes"].values() for row in mode["cases"]):
        raise SystemExit(1)
