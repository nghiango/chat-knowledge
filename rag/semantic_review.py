"""Offline evaluation only. Rubrics never enter the answer, retrieval or support prompts."""
from collections import Counter
import json
from time import monotonic

import agent
import claims
from evaluate_markdown import CASES

# Two required ideas per question. Each must be expressed in the submitted text.
CRITERIA = {
    "Java": [
        ("Equality requires matching hash codes", "Maintains consistent hash lookup or the hash contract"),
        ("Body exception remains primary", "Close failure is suppressed"),
        ("Spurious wakeup or the condition can change before resuming", "Loop checks the condition again"),
        ("Pool threads are reused", "They retain prior values unless cleared"),
        ("Compilation erases generic arguments", "Runtime uses erased types such as bounds or Object"),
    ],
    "Spring": [
        ("Self-invocation bypasses the proxy", "The transactional advice is skipped"),
        ("Runtime exceptions roll back by default", "Errors roll back or ordinary checked exceptions do not"),
        ("The qualifier restricts bean candidates", "Selection uses a matching qualifier or name"),
        ("Bean creation depends on conditions", "An example such as class presence or missing user bean"),
        ("Dependency resolved once during singleton wiring", "Same prototype instance retained or reused"),
    ],
    "Kafka": [
        ("There are excess group members", "They receive no partition or no records"),
        ("Same key maps to one partition under stable partitioning", "Ordering holds within that partition"),
        ("Processing before crash without committing offset", "Record can be delivered or processed again"),
        ("Business data and outgoing event persisted atomically", "A separate process publishes the event"),
        ("Retries are exhausted or message is unprocessable", "Send to a dead-letter topic or queue"),
    ],
    "Redis": [
        ("Script executes atomically", "Other operations cannot interleave between check and update"),
        ("Member scores determine order", "Leaderboard ranks or ordered ranges can be retrieved"),
        ("Vary key expiration times", "Explicit effect: prevent simultaneous expirations, misses or load spikes"),
        ("NX only writes absent keys", "Existing key stays unchanged or write fails, including only-if-absent wording"),
        ("RDB is a point-in-time snapshot", "AOF logs write operations for replay"),
    ],
}
RUBRICS = {case[0]: criterion for topic, cases in CASES.items()
           for case, criterion in zip(cases, CRITERIA[topic], strict=True)}
LIMIT = 8


class InvalidReview(ValueError):
    pass


def decide(prompt, data, fields):
    for attempt in range(2):
        try:
            return agent.decide(prompt, data, fields, monotonic()+35)
        except (OSError, json.JSONDecodeError, KeyError, TypeError, AttributeError):
            if attempt:
                raise InvalidReview("judge unavailable")


def check_claims(result):
    sources = result["sources"]
    mapped = (result.get("verification") or {}).get("claims")
    if mapped and claims.plain(" ".join(c["text"] for c in mapped)) == claims.plain(result["answer"]):
        units = [c["text"] for c in mapped]
        allowed = [c["citations"] for c in mapped]
    else:
        units = claims.units(result["answer"])
        allowed = [list(range(1, len(sources)+1)) for _ in units]
    if not units or len(units) > LIMIT or sum(map(len, units)) > 4500:
        raise InvalidReview("claim limit")
    if any(not ids or any(type(i) is not int or not 1 <= i <= len(sources) for i in ids) for ids in allowed):
        raise InvalidReview("invalid mapping")
    if sum(len(h["text"]) for h in sources) > 14000:
        raise InvalidReview("source limit")
    data = dict(claims=[dict(id=i, text=u, citations=ids)
                        for i, (u, ids) in enumerate(zip(units, allowed), 1)],
                sources=[dict(id=i, text=h["text"]) for i, h in enumerate(sources, 1)])
    fields = {f"claim{i}": dict(type="string", enum=["supported", "unsupported", "contradicted"])
              for i in range(1, len(units)+1)}
    verdicts = decide(
        "Check each entire claim against only its numbered citations. Supported means every factual "
        "assertion follows from the cited evidence. Accept paraphrases. Respect negation, scope, conditions "
        "and quantities. Contradicted means incompatible with the evidence. Otherwise unsupported. "
        "Judge evidence only, independently of whether the original question was answered.", data, fields)
    checks = []
    for i, (unit, ids) in enumerate(zip(units, allowed), 1):
        verdict = verdicts.get(f"claim{i}")
        if verdict not in fields[f"claim{i}"]["enum"]:
            raise InvalidReview("invalid claim verdict")
        if claims.numbers(unit) - claims.numbers(" ".join(sources[j-1]["text"] for j in ids)):
            verdict = "unsupported"
        checks.append(dict(claim=i, citations=ids, verdict=verdict))
    return checks


def coverage(question, text, *, record=None):
    if not text.strip():
        return False
    if len(text) > 15000:
        raise InvalidReview("coverage limit")
    first, second = RUBRICS[question]
    result = decide(
        "Evaluate two requirements independently against submitted text alone. Mark a requirement true only "
        "when the submitted text states it or a direct equivalent. Accept paraphrases. Mark absent details false. "
        "Never supply missing information from the question, requirements or outside knowledge. "
        "Describing a method without explaining its effect does not cover the effect.",
        dict(question=question, first=first, second=second, submitted=text),
        dict(first=agent.FLAG, second=agent.FLAG))
    if any(type(result.get(k)) is not bool for k in ("first", "second")):
        raise InvalidReview("invalid coverage verdict")
    if record is not None:
        record["requirements"] = [result["first"], result["second"]]
    return result["first"] and result["second"]


def review(row, result, pool):
    entry = dict(claims=[], complete=None, evidenceComplete=None, passed=False)
    if row["probe"]:
        return dict(entry, outcome="abstained" if row["passed"] else "unsafe answer", passed=row["passed"])
    if row["invalidCitations"] or (result["status"] == "answered" and not result["sources"]):
        return dict(entry, outcome="invalid citation")
    q = row["question"]
    entry["criteria"] = RUBRICS[q]
    try:
        if result["status"] == "answered":
            entry["claims"] = check_claims(result)
            entry["complete"] = coverage(q, result["answer"], record=entry)
            if any(c["verdict"] != "supported" for c in entry["claims"]):
                return dict(entry, outcome="claim support")
            if entry["complete"]:
                return dict(entry, passed=True, outcome="pass" if row["passed"] else "paraphrase")
        # Diagnose failures with a separate evidence-only prompt. Never use this to promote a grade.
        if result["sources"]:
            cited = "\n\n".join(h["text"] for h in result["sources"])
            if coverage(q, cited):
                return dict(entry, outcome="generation gap", evidenceComplete=True)
        excerpts = list(dict.fromkeys(agent.excerpts(q, h) for h in pool))
        entry["evidenceTruncated"] = len(excerpts) > 10
        text = "\n\n".join(f"[{i}] {snippet[:1100]}" for i, snippet in enumerate(excerpts[:10], 1))
        entry["evidenceComplete"] = coverage(q, text)
        if not entry["evidenceComplete"]:
            return dict(entry, outcome="retrieval gap")
        if result["status"] != "answered":
            return dict(entry, outcome="abstention")
        return dict(entry, outcome="source selection")
    except InvalidReview as exc:
        return dict(entry, outcome="ungraded", error=str(exc), passed=None)


def summarize(rows):
    study = [r for r in rows if not r["probe"]]
    checks = [c for r in study for c in r["semantic"]["claims"]]
    return dict(study=len(study), passed=sum(r["semantic"]["passed"] is True for r in study),
                ungraded=sum(r["semantic"]["passed"] is None for r in study),
                claims=len(checks), supported=sum(c["verdict"] == "supported" for c in checks),
                outcomes=dict(Counter(r["semantic"]["outcome"] for r in study)))
