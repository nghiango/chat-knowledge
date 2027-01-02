"""One scoped alternative search for weak standalone Markdown explanations."""
import json
import re
from time import monotonic
from urllib.error import URLError

import agent
import answers
import claims
import focus
import grounding
import hierarchy
import ranking
import vectors

# Search vocabulary only. No benchmark questions or grading criteria enter the pipeline.
ALIASES = (
    ("ttl", "expiration", "expiry", "expire", "expires", "time to live"),
    ("jitter", "randomization", "randomized", "random variance", "staggered"),
    ("object.wait", "wait", "waiting"),
    ("loop", "while", "recheck", "iteration"),
    ("ordering", "order", "sequence", "ordered"),
    ("partitioning", "partitions", "partition", "partitioner"),
    ("poison message", "poison pill", "unprocessable message", "failed record"),
    ("retries", "retry", "retrying", "redelivery"),
    ("outbox", "outbox pattern", "event relay"),
    ("dual writes", "dual write", "dual-write", "dual writing"),
    ("concurrency", "concurrent", "parallelism"),
    ("deadlock", "circular wait"),
    ("rollback", "roll back", "rolled back"),
    ("latency", "response time", "delay"),
    ("lock", "mutex", "mutual exclusion"),
    ("deduplication", "deduplicate", "duplicate detection"),
    ("replication", "replica", "replicas"),
    ("garbage collection", "gc", "garbage collector"),
    ("dependency injection", "di", "injection"),
)


def contains(text, phrase):
    return bool(re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", text, re.I))


def covered(groups, text):
    return {i for i, group in enumerate(groups) if any(contains(text, term) for term in group)}


def rewrite(query, draft):
    if (not re.match(r"^(?:why|how|where|what happens|what does)\b", query, re.I)
            or ranking.identifiers(query) or hierarchy.request(query) or answers.format_instruction(query)
            or "\n" in query or re.search(r"\d|@|https?://", query)):
        return None
    groups = [group for group in ALIASES if any(contains(query, t) for t in group)]
    if not groups or (draft and len(groups) < 2):
        return None
    missing = set(range(len(groups))) - covered(groups, draft)
    if not missing:
        return None
    # Preserve topic anchors while substituting technical variants for missing concepts.
    phrase = query.strip().rstrip("?")
    for i in sorted(missing):
        group = groups[i]
        original = next(t for t in sorted(group, key=len, reverse=True) if contains(query, t))
        replacement = next((t for t in group if not contains(query, t)), original)
        phrase = re.sub(r"(?<!\w)" + re.escape(original) + r"(?!\w)", replacement, phrase, flags=re.I)
    phrase = re.sub(r"\brandom randomization\b", "randomized", phrase, flags=re.I)
    phrase = " ".join(w for w in ranking.terms(phrase) if w not in {"should", "can", "must", "add", "happens"})
    if len(ranking.terms(phrase)) < 2 or set(ranking.terms(phrase)) <= set(ranking.terms(query)):
        return None
    return phrase, groups


def matches_names(query, hit, groups):
    # A generic explanation cannot establish behavior for a named product or service.
    names = re.findall(r"\b[A-Z][a-zA-Z]+\b", query.partition(" ")[2])
    scope = " ".join(hit.get(k) or "" for k in ("filename", "relativeFolder", "section", "text"))
    return all(covered(groups, name) or contains(scope, name) for name in names)


def grounded(query, line, source):
    checked = answers.verify(dict(supported=True, answer=line, quotes=[line]), [source])
    return bool(grounding.validate(query, checked))


def excerpts(question, hit):
    for paragraph, source in focus.candidates(question, [hit]):
        yield paragraph, source
        # A later example can obscure a self-contained explanation at the start.
        first = re.split(r"(?<=[.!?]) +(?=[A-Z])", paragraph, maxsplit=1)[0]
        if len(first) >= 35 and first != paragraph and first.count("`") % 2 == 0:
            yield first, source


def priority(line, groups, anchors, why):
    causal = bool(re.search(r"\b(?:because|prevent\w*|avoid\w*|help\w*|so that|reduce\w*|"
                            r"ensur\w*|otherwise|due to|leads? to|causes?|result\w*|protect\w*)\b", line, re.I))
    purpose = bool(re.search(r"\b(?:to (?:ensure|avoid|prevent|reduce|protect|distribute)|because|so that)\b", line, re.I))
    return (len(covered(groups, line)), why and purpose, why and causal, why and not claims.numbers(line),
            len(agent.concepts(line) & anchors), -len(line))


def recover(query, first, collection, trace, deadline, publish):
    draft = first.get("answer") or ""
    plan = rewrite(query, draft)
    if not plan or deadline-monotonic() < 25:
        return None
    phrase, groups = plan
    if any(ranking.normalize(a["query"]) == phrase for a in trace.attempts):
        return None
    if publish:
        publish(dict(type="routing", route="recovery"))
    trace.phase("recovery")
    try:
        candidates = vectors.search(phrase, 10, collection=collection, markdown_query=query)
        hits = [h for h in candidates if focus.enabled(query, h)
                and ranking.evidence(query, h) in ranking.ACCEPTED]
        trace.record(phrase, candidates, hits)
        trace.observe("alternative_search", hits)
        anchors = agent.concepts(query) | agent.concepts(phrase)
        seen, choices = set(), []
        for hit in trace.pool:
            if not matches_names(query, hit, groups):
                continue
            for line, source in excerpts(query+" "+phrase, hit):
                if line in seen or len(agent.concepts(line) & anchors) < 2:
                    continue
                if not covered(groups, line) or not grounded(query, line, source):
                    continue
                seen.add(line)
                choices.append((line, source))
        why = query.lower().startswith("why ")
        choices.sort(key=lambda pair: priority(pair[0], groups, anchors, why), reverse=True)
        if not choices or deadline-monotonic() < 15:
            return None
        direct = [item for item in choices if len(covered(groups, item[0])) == len(groups)]
        choices = (direct or choices)[:8]
        trace.observe("recovery_candidates", [dict(text=line) for line, _ in choices])
        result = answers.extract_retry(query, choices, timeout=min(18, deadline-monotonic()-8))
        if not result or claims.conflicts(result["answer"], result["sources"], trace.pool):
            return None
        text = result["answer"]
        if len(covered(groups, text)) != len(groups) or deadline-monotonic() < 5:
            return None
        instruction = ("Does the excerpt answer the question directly? For a why question require the reason "
                       "or intended effect. Accept equivalent technical wording. Reject topic-only matches, "
                       "missing conditions and unrelated examples. Source headings identify the topic only.")
        context = dict(question=query, excerpts=text, headings=[h.get("section", "")[-160:] for h in result["sources"]])
        fields = dict(complete=agent.FLAG)
        if draft:
            context["previous"] = draft
            fields["improves"] = agent.FLAG
            instruction += " Also check whether it improves the previous answer without losing correct details."
        verdict = agent.decide(instruction, context, fields, min(deadline, monotonic()+15))
        if verdict.get("complete") is True and (not draft or verdict.get("improves") is True):
            trace.observe("recovery_verified", result["sources"])
            return result
    except (TimeoutError, URLError, json.JSONDecodeError, KeyError, TypeError):
        trace.observe("recovery_unavailable")
    return None
