"""Review Adaptive explanations with a question-only search plan and literal Markdown evidence."""
import json
import re
from time import monotonic
from urllib.error import URLError

import agent
import answers
import claims
import focus
import ranking
import vectors


def words(text):
    return {w.removesuffix("s") for w in re.findall(r"[^\W_]+", ranking.normalize(text))
            if w not in ranking.STOP and len(w) > 1}


def plan(query, draft, deadline):
    hints = agent.decide(
        "Identify the central technical term in the question and two specific concepts an explanation "
        "should cover. Give short search phrases for the mechanism and the outcome or condition. "
        "Prefer distinctive technical terms over generic words. No sentences.",
        dict(question=query), dict(subject=agent.TEXT, mechanism=agent.TEXT, outcome=agent.TEXT), deadline)
    anchor = hints.get("subject")
    if not isinstance(anchor, str) or not words(anchor) & words(query):
        return None
    terms = [w for w in ranking.terms(anchor) if w in ranking.terms(query)][:4]
    missing = []
    for field in ("mechanism", "outcome"):
        phrase = hints.get(field)
        if not isinstance(phrase, str):
            continue
        detail = [w for w in ranking.terms(phrase) if len(w) > 2 and w not in terms][:4]
        if detail and not words(" ".join(detail)) & words(draft):
            missing.extend(detail)
    if terms and missing:
        return terms, list(dict.fromkeys(missing))


def annotation_rows(annotation, hits):
    """Keep the condition and result cells together and ignore fenced examples."""
    token = re.compile(r"(?<![\w@])@" + re.escape(annotation) + r"\b")
    rows = {}
    for hit in hits:
        fence = None
        for raw in hit["text"].splitlines():
            line = raw.strip()
            if line.startswith(("```", "~~~")):
                if fence is None:
                    fence = line[:3]
                elif line.startswith(fence):
                    fence = None
                continue
            if (not fence and line.startswith("|") and line.endswith("|") and line.count("|") >= 3
                    and line.count("`") % 2 == 0 and 35 <= len(line) <= 500 and token.search(line)):
                rows.setdefault(line, hit)
    return list(rows.items())[:6]


def prose_choices(query, phrase, pool, subject, details):
    choices = []
    seen = set()
    for hit in pool:
        for line, source in focus.candidates(query + " " + phrase, [hit]):
            tokens = words(line)
            if (line in seen or not tokens & details or not tokens & subject
                    or len(tokens & words(query)) < 2):
                continue
            seen.add(line)
            choices.append((line, source))
    choices.sort(key=lambda item: len(words(item[0]) & (details | subject)), reverse=True)
    return choices[:6]


def review(query, first, collection, trace, deadline, publish):
    if (not re.match(r"^(why |how (?:does|do|can) |what does |where should )", query, re.I)
            or len(ranking.terms(query)) < 3 or not any(focus.enabled(query, h) for h in trace.pool)
            or monotonic() + 10 >= deadline):
        return None
    trace.phase("completeness")
    try:
        names = re.findall(r"(?<![\w@])@([A-Z]\w+)", query)
        annotation = names[0] if len(names) == 1 else None
        gap = ([annotation], []) if annotation else plan(query, first.get("answer") or "", deadline)
        if not gap or monotonic() + 8 >= deadline:
            return None
        anchors, missing = gap
        phrase = " ".join(anchors + missing)
        if publish:
            publish(dict(type="routing", route="focused"))
        candidates = vectors.search(phrase, 10, collection=collection, markdown_query=query)
        hits = [h for h in candidates if focus.enabled(query, h)
                and ranking.evidence(query, h) in ranking.ACCEPTED]
        trace.record(phrase, candidates, hits)
        trace.observe("detail_search", hits)
        subject, details = words(" ".join(anchors)), words(" ".join(missing))
        choices = (annotation_rows(annotation, hits) if annotation
                   else prose_choices(query, phrase, trace.pool, subject, details))
        if not choices or monotonic() + 5 >= deadline:
            return None
        trace.observe("detail_candidates", [dict(text=line) for line, _ in choices])
        result = answers.extract_retry(query, choices, timeout=min(20, deadline-monotonic()))
        if not result or claims.conflicts(result["answer"], result["sources"], trace.pool):
            return None
        # Do not trade away stronger coverage of the original question for a guessed term.
        before = words(first.get("answer") or "")
        after = words(result["answer"])
        if annotation:
            if not after - before or "@" + annotation not in result["answer"]:
                return None
            result["answer"] = "\n\n".join(" — ".join(cell.strip() for cell in line.strip("|").split("|"))
                                                 for line in result["answer"].split("\n\n"))
        elif (not after & details or len(after & words(query)) < len(before & words(query))
              or len(after) < 6):
            return None
        trace.observe("detail_verified", result["sources"])
        return result
    except (TimeoutError, URLError, json.JSONDecodeError, KeyError, TypeError):
        trace.observe("detail_unavailable")
        return None
