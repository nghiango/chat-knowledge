"""Check specific claims, citation provenance and abstention with local generation."""
from unittest.mock import patch
import answers
import agent
import argparse

PASSAGE = "The city library lends books for 14 days. Its doors open at 9 am."
CASES = [
    ("How long can I borrow library books?", ("14 days", "two weeks")),
    ("What time does the library open?", ("9 am", "9:00 am", "9 a.m.", "9:00 a.m.")),
    ("What time does the library close?", ()),
    ("What is the library's street address?", ()),
]


def evaluate(engine=answers):
    hit = dict(text=PASSAGE, score=1.0, documentId="fixture", filename="library.txt",
               chunkIndex=0, page=None)
    failures = []
    with patch.object(answers.vectors, "search", return_value=[hit]):
        for query, facts in CASES:
            result = engine.answer(query, 1)
            if facts:
                ok = result["sources"] == [hit] and any(
                    fact in result["answer"].casefold() for fact in facts)
            else:
                ok = result["status"] == "insufficient_evidence"
            print("PASS" if ok else "FAIL", query, result["answer"])
            if not ok:
                failures.append(query)
    if failures:
        raise SystemExit(f"{len(failures)} answer checks failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--agentic", action="store_true")
    evaluate(agent if parser.parse_args().agentic else answers)
