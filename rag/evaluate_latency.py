"""Read-only local study benchmark. Print markers, citation checks and elapsed time."""
import json
import re
import statistics
from time import perf_counter

import agent
from evaluate_technical import CASES, DEEP_CASES, AGENT_CASES


def run():
    cases = {"What is " + key + "?": [CASES[key]] for key in ("JMM", "PECS", "garbage collection")}
    cases.update(DEEP_CASES)
    cases.update(AGENT_CASES)
    rows = []
    for query, patterns in cases.items():
        start = perf_counter()
        result = agent.answer(query, 5)
        elapsed = round((perf_counter() - start) * 1000)
        verification = result.get("verification", {})
        claims = verification.get("claims", [])
        valid = bool(claims) and all(c["citations"] and all(1 <= i <= len(result["sources"])
                                   for i in c["citations"]) for c in claims)
        passed = valid and all(re.search(p, result["answer"], re.I) for p in patterns)
        row = dict(question=query, ms=elapsed, passed=passed, searches=result["searches"],
                   claims=len(claims), partial=verification.get("partial", False))
        rows.append(row)
        print(json.dumps(row), flush=True)
    times = [r["ms"] for r in rows]
    print(json.dumps(dict(passed=sum(r["passed"] for r in rows), total=len(rows),
                          medianMs=statistics.median(times), totalMs=sum(times))))
    return all(r["passed"] for r in rows)


if __name__ == "__main__":
    raise SystemExit(0 if run() else 1)
