"""Combine cosine similarity with SQLite FTS5 ranks while preserving raw scores."""
import re
import unicodedata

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


def hybrid(db, rows, query, limit):
    # The temporary index contains only verified, current revisions. Existing
    # vector databases require no conversion or persistent schema changes.
    words = terms(query)
    ranks = {}
    if words:
        db.execute("CREATE VIRTUAL TABLE temp.passages USING fts5(body, tokenize='unicode61')")
        db.executemany("INSERT INTO passages(rowid,body) VALUES (?,?)",
                       ((i, normalize(row["text"])) for i, row in enumerate(rows, 1)))
        expression = " OR ".join(f'"{word}"' for word in words)
        matches = db.execute("""SELECT rowid FROM passages WHERE passages MATCH ?
                                ORDER BY bm25(passages), rowid""", (expression,))
        ranks = {row[0]: rank for rank, row in enumerate(matches, 1)}

    codes = set(identifiers(query))

    def priority(pair):
        i, row = pair
        exact = bool(codes) and codes.issubset(identifiers(row["text"]))
        bonus = 0.20 / ranks[i] if i in ranks else 0
        return exact, row["score"] + bonus

    seen = set()
    results = []
    for _, row in sorted(enumerate(rows, 1), key=priority, reverse=True):
        key = normalize(row["text"])
        if key in seen:
            continue
        seen.add(key)
        results.append(row)
        if len(results) == limit:
            break
    return results
