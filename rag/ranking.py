"""Combine cosine similarity with SQLite FTS5 ranks while preserving raw scores."""
import re
import unicodedata

import rerank
import hierarchy

STOP = set("a an and are as at be by do does for from how i in is it of on or the to was what when where which who why with".split())


def normalize(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def terms(query):
    return list(dict.fromkeys(t for t in re.findall(r"[^\W_]+", normalize(query))
                              if t not in STOP))[:40]


def identifiers(query):
    return [token for token in re.findall(r"\w+(?:[-./:]\w+)*", normalize(query))
            if any(ch.isdigit() for ch in token) and any(ch.isalpha() for ch in token)]


def matches_id(query, text):
    codes = identifiers(query)
    return bool(codes) and set(codes).issubset(identifiers(text))


def bigrams(text):
    # SQLite's default tokenizer can treat an entire Japanese sentence as one term.
    return {run[i:i+2] for run in re.findall(r"[ぁ-ヿ一-鿿]+", text)
            for i in range(len(run) - 1)}


def overlaps(a, b):
    short, long = sorted((a, b), key=len)
    return (len(short) >= max(100, .9 * len(long)) and short in long
            and re.findall(r"\d+", short) == re.findall(r"\d+", long))


def subject(query):
    """Only promote explanations for short standalone definition requests."""
    bare = normalize(query).rstrip("?.!")
    if re.fullmatch(r"[a-z]{2,10}", bare) and bare not in STOP:
        return bare
    match = re.fullmatch(r"(?:what (?:is|are)|define|explain)\s+(?:(?:a|an|the)\s+)?"
                         r"([\w-]+(?: [\w-]+){0,4})[?.!]*", normalize(query))
    return match[1] if match and len(match[1]) <= 80 and terms(match[1]) else ""


def explanation(topic, text, folder=""):
    """Locate short explanatory sentences, skipping markup and fenced examples."""
    if " " in topic:
        prefix, last = topic.rsplit(" ", 1)
        if prefix in normalize(folder).split("/"):
            topic = last
    if not topic or topic.split()[-1] not in normalize(text):
        return "", ""
    key = re.escape(topic)
    noun = r"(?:the |an? )?(?:apache )?" + key
    expansion = r"(?:the )?(?:[\w-]+ ){1,8}\(" + key + r"\)"
    heading = ""
    fenced = False
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.lstrip().startswith(("```", "~~~")):
            # A chunk may start inside a fence. A following heading resets it.
            fenced = not fenced
            continue
        if line.startswith("#"):
            fenced = False
            heading = line.lstrip("# ").strip()
            continue
        line = line.strip()
        if fenced or "](" in line or "|" in line or line.startswith(("#", "???")):
            continue
        line = re.sub(r"^(?:[-*] |\d+\. |A: )", "", line).strip()
        # Join soft-wrapped definitions, without crossing a paragraph or Markdown boundary.
        if re.match(noun + r" (?:is|are) ", normalize(line)):
            for continuation in lines[i+1:i+4]:
                if (re.search(r"[.!?](?:\s|$)", line) or not continuation.strip()
                        or re.match(r"^\s*(?:[#>*~|`+-]|\d+[.)] )", continuation)
                        or "|" in continuation or "](" in continuation):
                    break
                line += " " + continuation.strip()
        sentence = re.split(r"(?<=[.!?])\s+", line, maxsplit=1)[0]
        if not 20 <= len(sentence) <= 400 or not sentence.endswith("."):
            continue
        plain = normalize(sentence.replace("**", "").replace("`", ""))
        # A glossary can qualify a term in the definition rather than the heading.
        # E.g. a bold "Isolation" entry whose explanation mentions transactions.
        qualifier, _, label = topic.rpartition(" ")
        if line.startswith("**") and re.match(re.escape(label) + r": ", plain):
            if not qualifier or re.search(r"\b" + re.escape(qualifier) + r"s?\b", plain):
                return "glossary", sentence
        if re.match(r"(?:" + noun + r"(?: \([a-z]{2,10}\))?|" + expansion + r")(?:, [^,]{1,100},)? "
                    r"(?:(?:is|are) (?:an? |the |backed by )|defines? |describes? |stands for |refers? to |(?:relationship )?guarantees? )", plain):
            if re.match(key + r" [—–-] [\w ,/-]{3,90}$", normalize(heading)):
                return "definition", heading + "\n" + sentence
            return "definition", sentence
        if re.match(noun + r"s? (?:publish(?:es)?|sends?|writes?|reads?|consumes?|receives?) ", plain):
            return "role", sentence
    return "", ""


def extract(query, row):
    return explanation(subject(query), row["text"], row.get("relativeFolder", ""))


def navigation(text):
    return text.count("](") >= 3 or text.count("--8<--") >= 3


ACCEPTED = {"section outline", "exact identifier", "definition", "glossary", "role", "semantic match"}


def evidence(query, row):
    text = row["text"]
    if row.get("structure") and hierarchy.request(query):
        return "section outline"
    if matches_id(query, text):
        return "exact identifier"
    kind, _ = extract(query, row)
    if kind:
        return kind
    if navigation(text):
        return "excluded navigation"
    return "semantic match" if row["score"] >= .30 else "below evidence threshold"


def hybrid(db, rows, query, limit, ids, *, diagnostics=False, rerank_enabled=True):
    words = terms(query)
    topic = subject(query)
    codes = set(identifiers(query))
    pairs = bigrams(query)
    depth = max(30, limit)
    # Cosine-sorted rows are already filtered by collection and revision.
    pool = set(range(min(depth, len(rows))))
    ranks = {}
    if words:
        eligible = {rowid: pos for pos, rowid in enumerate(ids)}
        expression = " OR ".join(f'"{word}"' for word in words)
        if topic and len(words) == 1 and not words[0].endswith("s"):
            expression += f' OR "{words[0]}s"'
        matches = db.execute("""SELECT rowid FROM passages WHERE passages MATCH ?
                                ORDER BY bm25(passages), rowid""", (expression,))
        positions = (eligible[row[0]] for row in matches if row[0] in eligible)
        for rank, pos in enumerate(positions, 1):
            ranks[pos] = rank
            if rank <= depth or (topic and extract(query, rows[pos])[0]):
                pool.add(pos)
    if codes or pairs:
        for i, row in enumerate(rows):
            if (codes and codes.issubset(identifiers(row["text"]))) or (pairs and pairs & bigrams(row["text"])):
                pool.add(i)

    def priority(i):
        row = rows[i]
        text = row["text"]
        exact = bool(codes) and codes.issubset(identifiers(text))
        kind, snippet = extract(query, row)
        nav = navigation(text) and not kind
        # Weighted reciprocal rank fusion plus a raw cosine contribution.
        semantic = 1 / (11 + i) if i < depth else 0
        lexical = 1 / (10 + ranks[i]) if ranks.get(i, depth + 1) <= depth else 0
        score = semantic + .65 * lexical + .18 * row["score"]
        if pairs:
            score += .15 * len(pairs & bigrams(text)) / len(pairs)
        if topic and re.search(r"(?<!\w)" + re.escape(topic) + r"(?!\w)", normalize(text)):
            score += .065
            if any(topic in normalize(line) for line in text.splitlines() if line.startswith("#")):
                score += .045
        if kind and ("(" + topic + ")" in normalize(snippet) or "\n" in snippet):
            score += .16
        if nav:
            score -= .16
        if diagnostics:
            row["scores"] = dict(semantic=semantic, keyword=.65 * lexical, cosine=.18 * row["score"],
                                 adjustments=score - semantic - .65 * lexical - .18 * row["score"],
                                 hybrid=score, exact=exact, extraction=kind)
            reason = evidence(query, row)
            row["ranking"] = dict(vectorRank=i+1, keywordRank=ranks.get(i), navigation=nav,
                                  evidence=reason, eligible=reason in ACCEPTED)
        return exact, {"definition": 3, "glossary": 2, "role": 1}.get(kind, 0), score, -i

    seen = set()
    results = []
    for i in sorted(pool, key=priority, reverse=True):
        row = rows[i]
        key = normalize(row["text"])
        if key in seen or any(overlaps(key, other) for other in seen):
            continue
        seen.add(key)
        results.append(row)
        if len(results) >= (max(limit, 12) if rerank.URL else limit):
            break
    if rerank_enabled:
        results = rerank.order(query, results)
    if codes:
        results.sort(key=lambda row: matches_id(query, row["text"]), reverse=True)
    return results[:limit]
