from collections import OrderedDict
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
from urllib.error import URLError

import sqlite_vec

import ranking
import sections
import hierarchy
import glossary
import retrieval
import markdown_context
import passage
import semantic_rank
import runtime

MODEL = runtime.EMBED_MODEL
WRITE_LOCK = Lock()
MODELS = runtime.MODELS
DIM, DATABASE = MODELS[MODEL]
ROOT = Path(os.getenv("DOCUMENTS_DIR", Path.home() / ".chat-knowledge/documents"))


# Bound the cache by source size as well as count. Do not retain raw JSON.
_MAPS = OrderedDict()
_MAP_LOCK = Lock()
_MAP_BYTES = 16 * 1024 * 1024


def remember(key, chunks, size):
    doc = sections.Document(chunks)
    doc.nodes = hierarchy.document_map(doc)
    if size <= _MAP_BYTES:
        with _MAP_LOCK:
            _MAPS[key] = (size, doc)
            while len(_MAPS) > 128 or sum(entry[0] for entry in _MAPS.values()) > _MAP_BYTES:
                _MAPS.popitem(last=False)
    return doc


def forget(document):
    with _MAP_LOCK:
        for key in list(_MAPS):
            if key[:2] == (ROOT, document):
                del _MAPS[key]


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
    glossary.ensure(db)
    return db


def clear_document(db, document, schema="main"):
    if db.execute(f"SELECT 1 FROM {schema}.sqlite_master WHERE name='glossary'").fetchone():
        db.execute(f"DELETE FROM {schema}.glossary WHERE document=?", (document,))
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
    return "\n".join(filter(None, (heading, chunk.get("context"), chunk["text"])))


def index(document, data, *, require_source=False):
    revision = hashlib.sha256(data).hexdigest()
    chunks = json.loads(data)
    if not isinstance(chunks, list) or not 1 <= len(chunks) <= 15000:
        raise ValueError("Invalid chunks")
    records = []
    for start in range(0, len(chunks), 8):
        batch = chunks[start:start+8]
        texts = [indexed_text(c) for c in batch]
        try:
            embeddings = list(embed(texts))
        except (URLError, TimeoutError) as error:
            # Retry only a transient timeout, before publishing any rows for this file.
            if not isinstance(getattr(error, "reason", error), TimeoutError):
                raise
            embeddings = list(embed(texts))
        for chunk, vector in zip(batch, embeddings, strict=True):
            records.append((vector, document, chunk["index"], chunk["page"],
                            chunk["text"], revision, MODEL))
    with WRITE_LOCK, closing(connect()) as db, db:
        if require_source and not (ROOT / document / "content").is_file():
            raise FileNotFoundError(document)
        clear_document(db, document)
        db.executemany("""INSERT INTO vectors
            (embedding, document_id, chunk_index, page, content, revision, model)
            VALUES (?, ?, ?, ?, ?, ?, ?)""", records)
        glossary.add(db, ((document, revision, c["index"], c["text"]) for c in chunks))
        rowids = dict(db.execute("SELECT chunk_index, rowid FROM vectors WHERE document_id=?", (document,)))
        db.executemany("INSERT INTO passages(rowid,body) VALUES (?,?)",
                       ((rowids[c["index"]], ranking.normalize(indexed_text(c))) for c in chunks))
    forget(document)
    name = ROOT / document / "name"
    if name.is_file() and name.read_text(encoding="utf-8").lower().endswith(".md"):
        remember((ROOT, document, revision), chunks, len(data))
    return status(document, revision)


def remove(document):
    forget(document)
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


def search(query, limit, *, hybrid=True, collection=None, diagnostics=False, expand=True, stages=None, markdown_query=None, audit=None):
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
            if audit is not None:
                audit.scan(db, [], [])
            return []
        terms = hierarchy.request(query) if hybrid and expand else set()
        page = hierarchy.page_number(query) if terms else 1
        if terms:
            query = hierarchy.PAGE.sub("", query.strip())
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
        if audit is not None:
            audit.scan(db, candidates, ids)
        if not hybrid:
            return candidates
        active = retrieval.DEFAULTS if stages is None else stages
        requested = limit
        semantic = not terms and semantic_rank.active(query)
        if semantic:
            limit = max(limit, semantic_rank.WINDOW)
        if markdown_query and markdown_context.technical(markdown_query):
            limit = max(limit, 12)
        rerank_passages = (passage.ENABLED and active == {"auto"} and not retrieval.rerank.URL
                           and "\n" not in query and not ranking.identifiers(query))
        if rerank_passages:
            limit = max(limit, passage.WINDOW)
        hits = retrieval.select(db, candidates, ids, query, limit, diagnostics, active,
                                lambda phrase: (query_vector(MODEL, phrase), MODEL))
        documents = {}
        # Several high-ranking children can resolve to the very same parent.
        # Preserve rank order and backfill from deeper candidates only on collisions.
        results = contextualize(db, [dict(h) for h in hits], query, documents, expand)
        if len(results) < len(hits) and len(hits) == limit and len(candidates) > limit:
            deeper = retrieval.select(db, candidates, ids, query, min(2*limit, len(candidates)),
                                      diagnostics, active, lambda phrase: (query_vector(MODEL, phrase), MODEL))
            selected = {(h["documentId"], h["chunkIndex"]) for h in hits}
            extra = [h for h in deeper if (h["documentId"], h["chunkIndex"]) not in selected]
            seen = {(h["documentId"], h["text"]) for h in results}
            results.extend(h for h in contextualize(db, extra, query, documents, expand)
                           if (h["documentId"], h["text"]) not in seen)
        if terms:
            outline = find_outline(db, candidates, terms, diagnostics, documents, page)
            if outline:
                results = [outline] + [h for h in results if (h["documentId"], h["chunkIndex"]) !=
                                       (outline["documentId"], outline["chunkIndex"])]
            elif page > 1:
                return []
        if rerank_passages:
            results = passage.order(query, results)
        if markdown_query:
            ordered = markdown_context.exact_order(markdown_query, results)
            results, seen = [], set()
            for hit in ordered:
                doc = documents.get(hit["documentId"])
                if doc and not hit.get("structure"):
                    markdown_context.enrich(doc, hit, markdown_query)
                # Distinct chunks may resolve to the same row after header restoration.
                identity = hit["documentId"], hit["text"]
                if identity not in seen:
                    seen.add(identity)
                    results.append(hit)
                    if len(results) == requested and not semantic:
                        break
        if semantic:
            results = semantic_rank.apply(query, results)
        return results[:requested]


def find_outline(db, candidates, terms, diagnostics, documents, page):
    # Only examine verified Markdown candidates from the selected collection.
    checked = set()
    best, score = None, 0
    by_chunk = {(h["documentId"], h["chunkIndex"]): (i, h) for i, h in enumerate(candidates, 1)}
    for row in candidates:
        key = row["documentId"]
        if key in checked or not row["filename"].lower().endswith(".md"):
            continue
        if key not in documents and not any(
                hierarchy.words(hierarchy.canonical(line)) & terms for line in row["text"].splitlines()
                if line.lstrip().startswith("#")):
            continue
        checked.add(key)
        doc = documents[key] if key in documents else current_document(db, key)
        if not doc:
            continue
        for node in doc.nodes:
            strength = hierarchy.match_score(node, terms)
            if strength <= score:
                continue
            hit = hierarchy.structured_hit(doc, node, row)
            if not hit:
                continue
            original = by_chunk.get((key, hit["chunkIndex"]))
            if not original:
                continue
            # Select the same section on every page, even when a weaker match is longer.
            score, best = strength, None
            if page > hit["sectionPages"]:
                if score == 3:
                    return None
                continue
            if page > 1:
                hit = hierarchy.structured_hit(doc, node, row, page)
            rank, anchor = original
            hit.update(score=anchor["score"], page=anchor["page"])
            best = hit
            if diagnostics:
                hit["scores"] = dict(headingPriority=strength)
                hit["ranking"] = dict(vectorRank=rank, keywordRank=None, navigation=False,
                                      evidence="section outline", eligible=True)
            if score == 3:
                return best
    return best


def current_document(db, key):
    # sources contains only current files hashed during this scoped search.
    revision = db.execute("SELECT revision FROM sources WHERE id=?", (key,)).fetchone()[0]
    cache_key = (ROOT, key, revision)
    with _MAP_LOCK:
        if cache_key in _MAPS:
            _MAPS.move_to_end(cache_key)
            return _MAPS[cache_key][1]
    try:
        data = (ROOT / key / "chunks.json").read_bytes()
    except FileNotFoundError:
        return None
    if hashlib.sha256(data).hexdigest() == revision:
        return remember(cache_key, json.loads(data), len(data))


def contextualize(db, hits, query, documents, expand):
    results = []
    seen = set()
    words = set(ranking.terms(query))
    for hit in hits:
        if hit["filename"].lower().endswith(".md"):
            key = hit["documentId"]
            if key not in documents:
                documents[key] = current_document(db, key)
            doc = documents[key]
            if not doc:
                continue
            index = hit["chunkIndex"]
            _, snippet = ranking.extract(query, hit)
            path, text, first, last = doc.locate(index, words, snippet.split("\n")[-1])
            if path:
                hit["section"] = path
            grouped = doc.parents[index][0] != doc.parents[index][1]
            if ((path or grouped) and text.strip() and not ranking.identifiers(query)
                    and (not ranking.subject(query) or (grouped and not snippet))):
                hit["text"] = text
                hit["contextStart"], hit["contextEnd"] = first, last
                if expand:
                    hierarchy.enrich(doc, doc.nodes, hit, words)
                if "ranking" in hit:
                    reason = ranking.evidence(query, hit)
                    hit["ranking"].update(evidence=reason, eligible=reason in ranking.ACCEPTED)
        identity = (hit["documentId"], hit["text"])
        if identity not in seen:
            seen.add(identity)
            results.append(hit)
    return results
