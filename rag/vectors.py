from functools import lru_cache
import hashlib
import json
import math
import os
import sqlite3
from threading import Lock
from contextlib import closing
from pathlib import Path
from urllib.request import Request, urlopen

import sqlite_vec

import ranking
import sections
import runtime

MODEL = runtime.EMBED_MODEL
WRITE_LOCK = Lock()
MODELS = runtime.MODELS
DIM, DATABASE = MODELS[MODEL]
ROOT = Path(os.getenv("DOCUMENTS_DIR", Path.home() / ".chat-knowledge/documents"))


def embed(texts):
    # Pool short windows so the encoder never silently truncates a long chunk.
    windows = [[text[i:i+200] for i in range(0, len(text), 200)] for text in texts]
    inputs = [part for group in windows for part in group]
    body = json.dumps(dict(model=MODEL, input=inputs, truncate=False)).encode()
    request = Request(runtime.OLLAMA_URL + "/api/embed", data=body,
                      headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=60) as response:
        rows = json.load(response)["embeddings"]
    if len(rows) != len(inputs) or any(len(row) != DIM for row in rows):
        raise ValueError("Unexpected embedding shape")
    offset = 0
    for group in windows:
        vector = list(map(sum, zip(*rows[offset:offset + len(group)])))
        offset += len(group)
        norm = math.hypot(*vector)
        if not norm or not math.isfinite(norm):
            raise ValueError("Invalid embedding")
        yield sqlite_vec.serialize_float32([value / norm for value in vector])


@lru_cache(maxsize=128)
def query_vector(model, query):
    vector, = embed([query])
    return vector


def connect(database=DATABASE):
    ROOT.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(ROOT / database)
    db.enable_load_extension(True)
    sqlite_vec.load(db)
    db.enable_load_extension(False)
    db.execute(f"""CREATE VIRTUAL TABLE IF NOT EXISTS vectors USING vec0(
        embedding float[{DIM}] distance_metric=cosine, document_id text,
        +chunk_index integer, +page integer, +content text, +revision text, +model text)""")
    # A single transaction upgrades existing databases, including on concurrent opens.
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='passages'").fetchone():
        with db:
            db.execute("BEGIN IMMEDIATE")
            if not db.execute("SELECT 1 FROM sqlite_master WHERE name='passages'").fetchone():
                db.execute("CREATE VIRTUAL TABLE passages USING fts5(body, tokenize='unicode61')")
                db.create_function("normalize_text", 1, ranking.normalize)
                db.execute("INSERT INTO passages(rowid,body) SELECT rowid,normalize_text(content) FROM vectors")
    return db


def clear_document(db, document, schema="main"):
    db.execute(f"""DELETE FROM {schema}.passages WHERE rowid IN
                   (SELECT rowid FROM {schema}.vectors WHERE document_id=?)""", (document,))
    db.execute(f"DELETE FROM {schema}.vectors WHERE document_id=?", (document,))


def status(document, revision):
    with closing(connect()) as db:
        count, = db.execute("""SELECT count(*) FROM vectors
            WHERE document_id=? AND revision=? AND model=?""",
                            (document, revision, MODEL)).fetchone()
    return dict(count=count, model=MODEL, dimensions=DIM)


def indexed_text(chunk):
    heading = chunk.get("section", "")
    return heading + "\n" + chunk["text"] if heading else chunk["text"]


def index(document, data, *, require_source=False):
    revision = hashlib.sha256(data).hexdigest()
    chunks = json.loads(data)
    if not isinstance(chunks, list) or not 1 <= len(chunks) <= 15000:
        raise ValueError("Invalid chunks")
    records = []
    for start in range(0, len(chunks), 8):
        batch = chunks[start:start+8]
        for chunk, vector in zip(batch, embed([indexed_text(c) for c in batch]), strict=True):
            records.append((vector, document, chunk["index"], chunk["page"],
                            chunk["text"], revision, MODEL))
    with WRITE_LOCK, closing(connect()) as db, db:
        if require_source and not (ROOT / document / "content").is_file():
            raise FileNotFoundError(document)
        clear_document(db, document)
        db.executemany("""INSERT INTO vectors
            (embedding, document_id, chunk_index, page, content, revision, model)
            VALUES (?, ?, ?, ?, ?, ?, ?)""", records)
        rowids = dict(db.execute("SELECT chunk_index, rowid FROM vectors WHERE document_id=?", (document,)))
        db.executemany("INSERT INTO passages(rowid,body) VALUES (?,?)",
                       ((rowids[c["index"]], ranking.normalize(indexed_text(c))) for c in chunks))
    return status(document, revision)


def remove(document):
    with WRITE_LOCK:
        stores = [name for _, name in MODELS.values() if (ROOT / name).is_file()]
        if not stores:
            return
        with closing(connect(stores[0])) as db, db:
            if len(stores) > 1:
                db.execute("ATTACH DATABASE ? AS secondary", (str(ROOT / stores[1]),))
                if db.execute("SELECT 1 FROM secondary.sqlite_master WHERE name='passages'").fetchone():
                    clear_document(db, document, "secondary")
                else:
                    db.execute("DELETE FROM secondary.vectors WHERE document_id=?", (document,))
            clear_document(db, document)


def search(query, limit, *, hybrid=True, collection=None, diagnostics=False):
    with closing(connect()) as db:
        # Filter before ranking so stale matches cannot displace valid results.
        db.execute("CREATE TEMP TABLE sources(id TEXT PRIMARY KEY, revision TEXT, name TEXT, folder TEXT)")
        for (document,) in db.execute("SELECT DISTINCT document_id FROM vectors WHERE model=?", (MODEL,)):
            directory = ROOT / document
            if directory.parent != ROOT or directory.is_symlink() or not (directory / "content").is_file():
                continue
            try:
                if collection is not None:
                    label = directory / "collection"
                    if (label.read_text(encoding="utf-8") if label.exists() else "") != collection:
                        continue
                name = (directory / "name").read_text(encoding="utf-8")
                folder = directory / "relativeFolder"
                relative = folder.read_text(encoding="utf-8") if folder.is_file() else ""
                digest = hashlib.sha256()
                with (directory / "chunks.json").open("rb") as source:
                    for block in iter(lambda: source.read(65536), b""):
                        digest.update(block)
            except FileNotFoundError:
                continue
            db.execute("INSERT INTO sources VALUES (?, ?, ?, ?)", (document, digest.hexdigest(), name, relative))
        if not db.execute("SELECT 1 FROM sources LIMIT 1").fetchone():
            return []
        vector = query_vector(MODEL, query)
        db.row_factory = sqlite3.Row
        rows = db.execute("""
            SELECT v.rowid AS vectorId, v.document_id AS documentId, s.name AS filename, s.folder AS relativeFolder,
                   v.chunk_index AS chunkIndex, v.page, v.content AS text,
                   1 - vec_distance_cosine(v.embedding, ?) AS score
            FROM vectors v JOIN sources s ON s.id=v.document_id AND s.revision=v.revision
            WHERE v.model=?
            ORDER BY score DESC, v.document_id, v.chunk_index LIMIT ?
        """, (vector, MODEL, -1 if hybrid else limit))
        candidates = [dict(row) for row in rows]
        ids = [row.pop("vectorId") for row in candidates]
        if not hybrid:
            return candidates
        hits = ranking.hybrid(db, candidates, query, limit, ids, diagnostics=diagnostics)
        return contextualize(db, hits, query)


def contextualize(db, hits, query):
    documents = {}
    results = []
    words = set(ranking.terms(query))
    for hit in hits:
        if hit["filename"].lower().endswith(".md"):
            key = hit["documentId"]
            if key not in documents:
                try:
                    data = (ROOT / key / "chunks.json").read_bytes()
                except FileNotFoundError:
                    continue
                revision = db.execute("SELECT revision FROM sources WHERE id=?", (key,)).fetchone()[0]
                if hashlib.sha256(data).hexdigest() != revision:
                    continue
                documents[key] = sections.Document(json.loads(data))
            doc = documents[key]
            index = hit["chunkIndex"]
            _, snippet = ranking.extract(query, hit)
            path, text, first, last = doc.locate(index, words, snippet.split("\n")[-1])
            if path:
                hit["section"] = path
            if path and text.strip() and not ranking.subject(query) and not ranking.identifiers(query):
                hit["text"] = text
                hit["contextStart"], hit["contextEnd"] = first, last
                if "ranking" in hit:
                    reason = ranking.evidence(query, hit)
                    hit["ranking"].update(evidence=reason, eligible=reason in ranking.ACCEPTED)
        results.append(hit)
    return results
