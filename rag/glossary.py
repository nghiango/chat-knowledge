"""Source-backed acronym discovery. Only exact initials qualify for expansion."""
import re

ACRONYM = r"[A-Z][A-Z0-9]{1,9}"
LONG = r"[A-Za-z][A-Za-z0-9-]*(?:[ ,]+[A-Za-z][A-Za-z0-9-]*){1,9}"
AFTER = re.compile(r"\b(" + LONG + r")\s*\((" + ACRONYM + r")\)")
BEFORE = re.compile(r"\b(" + ACRONYM + r")(?:\s*[:–—-]\s*| stands for |\s*\()(" + LONG + r")")


def discover(text):
    fenced = False
    for line in text.splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
            continue
        if fenced or "](" in line or not re.search("[A-Z]{2}", line):
            continue
        line = line.replace("**", "").replace("`", "")
        for pattern in (AFTER, BEFORE):
            for match in pattern.finditer(line):
                term, phrase = match.groups() if pattern is BEFORE else match.groups()[::-1]
                words = re.findall(r"[A-Za-z][A-Za-z0-9]*", phrase)
                selected = words[:len(term)] if pattern is BEFORE else words[-len(term):]
                if "".join(w[0].upper() for w in selected) == term and all(len(w) > 1 for w in selected):
                    yield term, " ".join(selected)


def add(db, rows):
    db.executemany("INSERT OR IGNORE INTO glossary VALUES (?, ?, ?, ?, ?)",
                   ((term, phrase, document, revision, index)
                    for document, revision, index, text in rows
                    for term, phrase in set(discover(text))))


def ensure(db):
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='glossary'").fetchone():
        return
    with db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='glossary'").fetchone():
            return
        db.execute("""CREATE TABLE glossary(
            term TEXT, phrase TEXT, document TEXT, revision TEXT, chunk INTEGER,
            PRIMARY KEY(term, phrase, document, revision, chunk))""")
        db.execute("CREATE INDEX glossary_document ON glossary(document)")
        add(db, db.execute("SELECT document_id,revision,chunk_index,content FROM vectors WHERE content IS NOT NULL"))


def lookup(db, query):
    """Only use a unique meaning in the active scope. Preserve location for diagnostics."""
    for token in list(dict.fromkeys(re.findall(r"\b[A-Za-z]{2,10}\b", query)))[:40]:
        if len(token) == 2 and not token.isupper():
            continue
        term = token.upper()
        rows = db.execute("""SELECT g.phrase,g.document,g.chunk,s.folder FROM glossary g JOIN sources s
                          ON g.document=s.id AND g.revision=s.revision WHERE g.term=?
                          ORDER BY g.phrase COLLATE NOCASE,g.document,g.chunk""", (term,)).fetchall()
        if not rows or len({row[0].casefold() for row in rows}) != 1:
            continue
        phrase, document, chunk, folder = rows[0]
        if phrase.casefold() not in query.casefold():
            return dict(term=term, expansion=phrase, documentId=document, chunkIndex=chunk,
                        domain=folder, occurrences=len(rows), confidence="repeated" if len(rows)>1 else "single")
