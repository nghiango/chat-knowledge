"""Deterministic checks for short factual answers, shared by both response modes."""
import re

import claims
import ranking

UNITS = {
    "ms": "millisecond", "sec": "second", "s": "second", "min": "minute",
    "hr": "hour", "h": "hour", "kb": "kb", "mb": "mb", "gb": "gb", "tb": "tb",
    "retry": "time", "retries": "time", "attempt": "time", "percent": "%",
}
NUMBER = r"(?<![\w.])\d+(?:[.,:]\d+)*(?!\d)"
MEASURE = re.compile(rf"({NUMBER})\s*(milliseconds?|ms|seconds?|secs?|s|minutes?|mins?|hours?|hrs?|h|"
                     r"days?|weeks?|months?|years?|times?|attempts?|retr(?:y|ies)|rows?|records?|"
                     r"requests?|bytes?|[kmgt]b|percent|%)(?!\w)")
PORT = re.compile(r"\bport\s*(?:(?:is|number|of)\s*){0,2}[:=]?\s*(\d+)\b")
OWNER = re.compile(r"\b(?:owns?|owner(?:ship)?|owned by|maintain(?:s|er|ed by)|responsible for)\b")
LOOKUP = re.compile(r"\b(?:how (?:long|many|much|often)|what (?:is the |file )?(?:format|port|size|limit|delay|timeout)|"
                    r"which queue|expires?|retention|retains?|maximum|minimum|batch size|retry delay)\b")
IGNORE = set("what which who how when where why give tell show list please does can should the a an for in is are do did me default keep keeps retain retains".split())


# For unambiguous property lookups, sharing a subject and unit is not enough.
PROPERTIES = [re.compile(pattern) for pattern in (
    r"\b(?:audit logs?|audit trail)\b",
    r"\b(?:timeout|time out|times out)\b",
    r"\b(?:cache|cached|caching|ttl)\b",
    r"\b(?:batch|batches|rows?)\b",
)]


def measures(text):
    for number, unit in MEASURE.findall(text):
        if unit not in UNITS:
            unit = unit.removesuffix("s")
        yield number, UNITS.get(unit, unit)
    for port in PORT.findall(text):
        yield port, "port"


def entity(query):
    names = {w.casefold() for w in re.findall(r"\b[A-Z][\w-]+\b", query)} - IGNORE
    if not names:
        subject = re.search(r"\b(?:does|do) (?:the )?([\w-]+)\b", query.casefold())
        if subject and subject[1] not in {"it", "we", "they", "i", "you"}:
            return subject[1]
        # Lowercase product names immediately preceding a resource type.
        names = set(re.findall(r"\b([\w-]+) (?:service|worker|importer|cache|audit logs|server|queue)\b",
                               query.casefold())) - IGNORE
    return next(iter(names)) if len(names) == 1 else None


def clean(text):
    return ranking.normalize(text.replace("*", "").replace("`", ""))


def support(query, unit, sources):
    """Bind values to statements before combining support from multiple sources."""
    if unit.lstrip().startswith(("~~~", "```")) or "|" in unit:
        return sources
    question, text = clean(query), clean(unit)
    values = set(measures(text))
    owner = bool(OWNER.search(question))
    port = bool(re.search(r"\bport\b", question))
    lookup = bool(LOOKUP.search(question) or owner or port)
    if not lookup and not values:
        return sources
    name = entity(query)
    properties = [pattern for pattern in PROPERTIES if pattern.search(question)]
    required = properties[0] if len(properties) == 1 and values and not port else None
    if port and not any(kind == "port" for _, kind in values):
        values.update((n, "port") for n in claims.numbers(text))
        if not values:
            return []
    # A bare numeric reply still has to come from this entity.
    bare = claims.numbers(text) - {n for n, _ in values}
    answer_terms = set(ranking.terms(text)) - set(ranking.terms(query))
    answer_terms -= {"owned", "owner", "owns", "by", "supplies", "last", "after", "up"}
    candidates = []
    for source in sources:
        covered, details = set(), set()
        for sentence in re.split(r"(?<=[.!?;])\s+|\n+", source["text"]):
            line = clean(sentence)
            if name and not re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", line):
                continue
            terms = answer_terms.intersection(ranking.terms(line))
            if owner and (not OWNER.search(line) or not terms):
                continue
            if required is None or required.search(line):
                covered.update(values.intersection(measures(line)))
            covered.update(bare.intersection(claims.numbers(line)))
            details.update(terms)
            if text in line:
                details.add(text)
        candidates.append((source, covered, details))

    missing = values | bare
    kept, seen = [], set()
    # Process quantity evidence first so an unrelated citation sharing only
    # generic words with a stronger passage cannot survive on that basis.
    for source, covered, details in sorted(candidates, key=lambda c: -len(c[1])):
        if missing & covered or details - seen:
            kept.append(source)
            missing -= covered
            seen.update(details)
    return [] if missing else [s for s in sources if s in kept]


def validate(query, result):
    if not result or result.get("status") != "answered":
        return result
    sources = result["sources"]
    verification = result.get("verification")
    if verification:
        rows = []
        for claim in verification["claims"]:
            selected = [sources[i-1] for i in claim["citations"]]
            kept = support(query, claim["text"], selected)
            if not kept:
                return None
            rows.append((claim["text"], kept, claim["method"]))
        return claims.mapped(result, rows, verification["removed"], verification["missing"])
    kept = []
    for unit in claims.units(result["answer"]):
        evidence = support(query, unit, sources)
        if not evidence:
            return None
        kept.extend(s for s in evidence if s not in kept)
    return dict(result, sources=kept) if kept else None
