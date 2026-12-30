"""Optional retrieval stages. Every alternative operates on the same scoped rows."""
import math
import os
import re
from collections import defaultdict

import glossary
import ranking
import rerank
import sections

OPTIONS = {"multi", "documents", "dedup"}
DEFAULTS = frozenset(filter(None, os.getenv("RETRIEVAL_STAGES", "auto").split(",")))
if DEFAULTS - OPTIONS and DEFAULTS != {"auto"}:
    raise ValueError("RETRIEVAL_STAGES supports auto or a subset of multi,documents,dedup")


def active(query, stages):
    if stages != {"auto"}:
        return stages
    # Do not disturb direct definitions, full questions, or resolved conversation history.
    if (ranking.subject(query) or "\n" in query or ranking.identifiers(query)
            or re.match(r"^(?:what|how|why|when|which|where|who|explain|describe|define)\b", query, re.I)):
        return set()
    return OPTIONS if 2 <= len(ranking.terms(query)) <= 8 else set()


def variant(db, query):
    if "\n" in query or ranking.identifiers(query):
        return None, None
    hint = glossary.lookup(db, query)
    if hint:
        phrase = re.sub(r"\b" + hint["term"] + r"\b", hint["expansion"], query, flags=re.I)
        return phrase[:300], hint
    cleaned = re.sub(r"^(?:what (?:is|are)|how (?:does|do)|why (?:does|do)|explain|describe|list) "
                     r"(?:(?:an?|the) )?", "", query.strip(), flags=re.I).rstrip("?.")
    if cleaned and ranking.normalize(cleaned) != ranking.normalize(query.rstrip("?.")):
        return cleaned[:300], None
    return None, None


def fuse(query, primary, secondary, documents, diagnostics):
    # Use primary rank as the tie breaker. Cap the influence of long documents.
    rows, ranks = {}, defaultdict(float)
    for hits, weight in ((primary, 1.), (secondary, .7)):
        for rank, row in enumerate(hits, 1):
            key = row["documentId"], row["chunkIndex"]
            rows.setdefault(key, row)
            ranks[key] += weight / (10 + rank)
    support = defaultdict(list)
    for key, score in ranks.items():
        support[key[0]].append(score)
    bonus = {doc: .12 * sum(sorted(values, reverse=True)[:3]) if documents else 0.
             for doc, values in support.items()}

    def priority(key):
        hit = rows[key]
        if diagnostics:
            hit.setdefault("scores", {}).update(fusion=ranks[key], documentBonus=bonus[key[0]])
        return (ranking.matches_id(query, hit["text"]), bool(ranking.extract(query, hit)[0]),
                ranks[key] + bonus[key[0]])
    return [rows[key] for key in sorted(rows, key=priority, reverse=True)]


def compatible(a, b):
    # A similar embedding is insufficient when facts, negation or identifiers differ.
    def protected(text):
        return re.findall(r"`[^`]+`|\b\w*\d\w*\b|\b(?:no|not|never|without|cannot|only|except|must|may)\b|[<>!=]+",
                          text.casefold())
    if protected(a) != protected(b):
        return False
    left, right = set(a.casefold().split()), set(b.casefold().split())
    return bool(left and right) and len(left & right) / len(left | right) >= .8


def diversify(db, hits, ids, limit):
    kept, vectors = [], {}
    def embedding(hit):
        key = hit["documentId"], hit["chunkIndex"]
        if key not in vectors:
            vectors[key] = db.execute("SELECT embedding FROM vectors WHERE rowid=?", (ids[key],)).fetchone()[0]
        return vectors[key]

    def duplicate(a, b):
        if not compatible(a["text"], b["text"]):
            return False
        distance = db.execute("SELECT vec_distance_cosine(?,?)", (embedding(a), embedding(b))).fetchone()[0]
        return distance is not None and distance <= .035

    for hit in hits:
        if not any(duplicate(hit, other) for other in kept):
            kept.append(hit)
        if len(kept) == limit:
            break
    return kept


def select(db, candidates, ids, query, limit, diagnostics, stages, embed):
    stages = active(query, stages)
    alt, hint = variant(db, query) if "multi" in stages else (None, None)
    depth = max(limit, 12 if rerank.URL or stages else limit)
    if alt or "dedup" in stages:
        depth = max(depth, min(40, limit*2))
    primary = ranking.hybrid(db, candidates, query, depth, ids, diagnostics=diagnostics, rerank_enabled=False)
    secondary = []
    if alt:
        try:
            params = embed(alt)
        except (OSError, ValueError, KeyError):
            # The original hybrid search still works if the optional embedding fails.
            return rerank.order(query, primary[:20])[:limit] if rerank.URL else primary[:limit]
        scores = dict(db.execute("""SELECT v.rowid,1-vec_distance_cosine(v.embedding,?)
            FROM vectors v JOIN sources s ON v.document_id=s.id AND v.revision=s.revision
            WHERE v.model=?""", params))
        # Use the primary snapshot. Exclude any rows replaced during the second lookup.
        pairs = sorted(((i, rowid) for i, rowid in enumerate(ids) if rowid in scores),
                       key=lambda p: -scores[p[1]])
        copies = [dict(candidates[i], score=scores[rid]) for i, rid in pairs]
        secondary = ranking.hybrid(db, copies, alt, depth, [r for _, r in pairs],
                                   diagnostics=diagnostics, rerank_enabled=False)
        originals = {(h["documentId"], h["chunkIndex"]): h["score"] for h in candidates}
        for hit in secondary:
            hit["score"] = originals[hit["documentId"], hit["chunkIndex"]]
    hits = (fuse(query, primary, secondary, "documents" in stages, diagnostics)
            if secondary or "documents" in stages else primary)
    if diagnostics and alt:
        for hit in hits:
            hit["scores"].update(alternative=alt, glossary=hint)
    if rerank.URL:
        hits = rerank.order(query, hits[:20]) + hits[20:]
    if ranking.identifiers(query):
        hits.sort(key=lambda row: ranking.matches_id(query, row["text"]), reverse=True)
    if "dedup" in stages:
        lookup = {(h["documentId"], h["chunkIndex"]): rid for h, rid in zip(candidates, ids)}
        return diversify(db, hits, lookup, limit)
    return hits[:limit]


def estimate(text):
    return sum(math.ceil(len(m[0])/4) for m in sections.TOKENS.finditer(text))


def budget(texts, maximum=4200):
    """Share estimated evidence tokens while reserving room for every passage."""
    costs = [estimate(text) for text in texts]
    if sum(costs) <= maximum:
        return texts
    allocations = [0] * len(texts)
    for count, index in enumerate(sorted(range(len(texts)), key=costs.__getitem__)):
        allocations[index] = min(costs[index], maximum // (len(texts)-count))
        maximum -= allocations[index]
    result = []
    for text, allowance in zip(texts, allocations):
        end = sections.token_end(text, allowance)
        if end < len(text):
            boundary = text.rfind("\n", end//2, end)
            if boundary > 0:
                end = boundary
        result.append(text[:end])
    return result
