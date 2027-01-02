"""Exercise the actual offline reviewer with fixed, synthetic answers and citations."""
import json

import runtime
from evaluate_semantic import JUDGE
from semantic_review import CASES, review


def check():
    wiring = "The singleton receives its prototype dependency once at creation and keeps that same instance."
    expiration = "Random expiry offsets spread cache misses over time and avoid simultaneous reloads."
    cases = [
        ("equivalent wording", "Spring", 4, wiring,
         "The dependency is wired a single time at startup and then reused.", True),
        ("opposite meaning", "Spring", 4, wiring,
         "A new prototype is injected every time a method runs.", False),
        ("missing effect", "Redis", 2, expiration, "The expiry offset is randomized.", False),
        ("unsupported addition", "Redis", 2, expiration,
         "Jitter staggers expiration to prevent simultaneous reloads. It also encrypts cached data.", False),
        ("different property", "Redis", 2, "Redis supports keys with expiration times.",
         "TTL jitter staggers expiry so requests do not all miss at once.", False),
        ("equivalent mechanism", "Redis", 2, expiration,
         "Jitter staggers expirations so the cache does not need to reload everything at once.", True),
    ]
    rows = []
    with runtime.using_model(JUDGE):
        for label, topic, i, source, answer, expected in cases:
            question = CASES[topic][i][0]
            hit = dict(text=source)
            grade = review(dict(question=question, probe=False, passed=False, invalidCitations=[]),
                           dict(status="answered", answer=answer, sources=[hit]), [hit])
            rows.append(dict(case=label, expected=expected, actual=grade["passed"], outcome=grade["outcome"]))
    return dict(judge=JUDGE, cases=rows)


if __name__ == "__main__":
    report = check()
    print(json.dumps(report, indent=2))
    raise SystemExit(int(any(r["actual"] != r["expected"] for r in report["cases"])))
