"""Bounded two-fact planning for standalone questions with an implicit comparison or dependency."""
import re
from time import monotonic
from urllib.error import URLError

import agent
import claims
import focus
import grounding
import presentation
import ranking
import vectors


def eligible(query):
    if (not 12 <= len(query) <= 320 or "\n" in query or presentation.format_instruction(query)
            or presentation.detailed(query) or ranking.identifiers(query)):
        return False
    return bool(re.search(r"\b(?:compare|contrast|differs?|difference|versus|vs|instead of|rather than|"
                          r"compared (?:with|to)|trade-?offs?|both|between)\b", query, re.I)
                or (re.match(r"^(?:how|why|what happens)\b", query, re.I)
                    and re.search(r"\b(?:and|while|when|if|across)\b", query, re.I)))


def explicit(query):
    """Keep multiword names and the comparison dimension intact."""
    text = query.strip().rstrip("?.")
    for pattern in (
        r"(?:compare|contrast|(?:what is )?the difference between) (.+?) (?:and|with|to) (.+)",
        r"how (?:does|do) (.+?) differ from (.+)",
        r"how (?:do|does) (.+?) and (.+?) differ(.*)",
        r"(.+?) (?:vs[.]?|versus|instead of|rather than) (.+)",
    ):
        match = re.fullmatch(pattern, text, re.I)
        if not match:
            continue
        left, right, *tail = match.groups()
        parts = re.split(r" (?:when|for|on|in terms of|with respect to|during) ", right, maxsplit=1, flags=re.I)
        suffix = " ".join(parts[1:] + tail).strip()
        return dict(first=f"{left} {suffix}".strip(), second=f"{parts[0]} {suffix}".strip())


def plan(query, deadline):
    result = explicit(query) or agent.decide(
        "Break the question into two distinct facts needed to answer it. For a comparison search each side "
        "separately on the requested dimension. For a causal question search the condition and the effect. "
        "Return only two short keyword phrases. Preserve exact technical names from the question. "
        "Do not predict answers. Return empty strings if only one fact is needed.",
        dict(question=query), dict(first=agent.TEXT, second=agent.TEXT), deadline)
    phrases = [result.get(key) for key in ("first", "second")]
    if any(not isinstance(p, str) or not p.strip() or len(p) > 120 or "\n" in p for p in phrases):
        return None
    # Only user-supplied terms drive retrieval. A model cannot introduce a new entity.
    vocab = agent.concepts(query)
    needs = []
    for phrase in phrases:
        tokens = [w for w in re.findall(r"[@\w+#./-]+", phrase)
                  if agent.concepts(w) & vocab and w.casefold() in query.casefold()]
        need = " ".join(tokens[:9])
        if not agent.concepts(need):
            return None
        needs.append(need)
    a, b = map(agent.concepts, needs)
    if not a-b or not b-a:
        return None
    return needs


def retrieve(need, other, collection, trace):
    candidates = vectors.search(need, 8, collection=collection, markdown_query=need)
    unique = agent.concepts(need) - agent.concepts(other)
    terms = agent.concepts(need)
    capitals = agent.concepts(" ".join(re.findall(r"\b[A-Z]{2,}\b", need))) & unique
    passages = {}
    for hit in candidates:
        if not focus.enabled(need, hit) or ranking.evidence(need, hit) not in ranking.ACCEPTED:
            continue
        for line, _ in focus.candidates(need, [hit]):
            words = agent.concepts(line)
            if not (capitals or unique) & words or not line.endswith("."):
                continue
            if re.match(r"(?i)^(?:explain|compare|discuss|review|describe|show)\b", line):
                continue
            # A full sentence makes the selected evidence checkable before drafting.
            score = (len(unique & words), len(terms & words), hit["score"], -len(line))
            if line not in passages or score > passages[line][0]:
                passages[line] = (score, dict(hit, text=line))
    hits = [source for _, source in sorted(passages.values(), key=lambda item: item[0], reverse=True)]
    trace.record(need, candidates, hits[:4])
    trace.attempts[-1]["purpose"] = "Evidence for a planned fact"
    trace.observe("fact_search", hits[:4])
    return hits[:4]


def choose(query, needs, groups, deadline):
    data = dict(question=query)
    fields = {}
    for key, need, hits in zip(("left", "right"), needs, groups):
        data[key] = dict(need=need, passages=[dict(id=i, text=h["text"]) for i, h in enumerate(hits, 1)])
        fields[key] = dict(type="integer", minimum=0, maximum=len(hits))
    picks = agent.decide(
        "Before answering, check whether each fact is explicitly supported. Select one passage number "
        "from each fact's own list. Prefer complementary evidence that answers the requested dimension. "
        "If a fact is missing, select 0 for it. A mention alone is insufficient.", data, fields, deadline)
    sources = []
    for key, hits in zip(("left", "right"), groups):
        i = picks.get(key)
        if type(i) is not int or not 1 <= i <= len(hits):
            return None
        sources.append(hits[i-1])
    return sources


def synthesize(query, sources, pool, deadline):
    first, second = (h["text"] for h in sources)
    if claims.plain(first) == claims.plain(second) or claims.conflicts(first+" "+second, sources, pool):
        return None
    verdict = agent.decide(
        "Read both excerpts together. Does the first directly address one part of the question, "
        "and the second address the other? Are they complementary and sufficient to answer the entire "
        "question including the requested distinction or effect? Reject unrelated examples, missing "
        "conditions, contradictory details and redundant answers.",
        dict(question=query, evidence=[first, second]),
        dict(relevant=agent.FLAG, complete=agent.FLAG), deadline)
    if not all(verdict.get(k) is True for k in ("relevant", "complete")):
        return None
    rows = [(s["text"], [s], "extract") for s in sources]
    text = first+"\n\n"+second
    return grounding.validate(query, claims.mapped(dict(status="answered", answer=text), rows))


def attempt(query, collection, trace, deadline, publish=None):
    if agent.MAX_SEARCHES < 2 or not eligible(query) or deadline-monotonic() < 40:
        return None
    deadline = min(deadline-25, monotonic()+55)
    trace.phase("evidence_plan")
    if publish:
        publish(dict(type="routing", route="planned"))
    try:
        needs = plan(query, deadline)
        if not needs:
            return None
        groups = []
        for need, other in (needs, needs[::-1]):
            if deadline-monotonic() < 5:
                return None
            groups.append(retrieve(need, other, collection, trace))
        selected = choose(query, needs, groups, deadline) if all(groups) else None
        if not selected:
            trace.observe("fact_missing")
            return None
        trace.observe("facts_covered", selected)
        result = synthesize(query, selected, trace.pool, deadline)
        trace.observe("plan_verified" if result else "plan_rejected", selected)
        return result
    except (TimeoutError, URLError, ValueError, KeyError, TypeError):
        trace.observe("plan_unavailable")
        return None
