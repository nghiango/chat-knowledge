"""Local model comparisons. No document bodies, generated answers or chat records in reports."""
import hashlib
import json
import re
import os
import statistics
import sys
import tempfile
from pathlib import Path
from time import perf_counter
from urllib.request import Request, urlopen
from contextlib import closing, nullcontext
from unittest.mock import patch

import evaluate_advanced
import runtime
import vectors


def resources(model):
    def size(endpoint, key):
        with urlopen(runtime.OLLAMA_URL + "/api/" + endpoint, timeout=5) as response:
            models = json.load(response)["models"]
        item = next((x for x in models if x["name"] in (model, model + ":latest")), {})
        return item.get(key)
    return dict(diskBytes=size("tags", "size"), loadedBytes=size("ps", "size"))


def sample(root, *, full=False):
    # Choose documents independently of either encoder. Retain complete documents and hard negatives.
    import sqlite3
    index = root / runtime.MODELS[os.environ.get("BENCH_SOURCE_MODEL", vectors.MODEL)][1]
    with closing(sqlite3.connect(index.as_uri() + "?mode=ro", uri=True)) as db:
        revisions = dict(indexed_docs(db))
    docs = {}
    for name, revision in sorted(revisions.items()):
        folder = root / name
        if folder.parent != root or folder.is_symlink() or not (folder / "content").is_file():
            continue
        path = folder / "chunks.json"
        if not path.is_file():
            continue
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != revision:
            continue
        if full:
            docs[name] = revision
            continue
        chunks = json.loads(data)
        if len(chunks) > 80:
            continue
        docs[name] = (revision, [vectors.indexed_text(c).casefold() for c in chunks])
    if not docs:
        raise ValueError("No current indexed documents available")
    if full:
        return docs
    selected = set()
    for query in evaluate_advanced.CASES:
        terms = set(vectors.ranking.terms(query)) - {"explain", "between", "difference", "both", "use"}
        def score(doc):
            return max(sum(t in chunk for t in terms) for chunk in docs[doc][1])
        selected.add(max(docs, key=score))
    selected.update(sorted(docs)[:24])
    return {name: docs[name][0] for name in sorted(selected)}


def indexed_docs(db):
    import sqlite_vec
    db.enable_load_extension(True)
    sqlite_vec.load(db)
    db.enable_load_extension(False)
    return db.execute("SELECT DISTINCT document_id, revision FROM vectors")


def embedding(*, rebuild=False, full=False):
    root = vectors.ROOT
    docs = sample(root, full=full)
    fingerprint = hashlib.sha256(json.dumps(docs, sort_keys=True).encode()).hexdigest()
    print("Embedding", len(docs), "documents", file=sys.stderr, flush=True)
    with tempfile.TemporaryDirectory() as tmp, patch.object(vectors, "ROOT", Path(tmp)):
        start = perf_counter()
        count = 0
        for i, (name, revision) in enumerate(docs.items(), 1):
            dest = Path(tmp) / name
            dest.mkdir()
            (dest / "content").touch()
            for field in ("chunks.json", "name", "relativeFolder", "collection"):
                src = root / name / field
                if src.is_file():
                    (dest / field).write_bytes(src.read_bytes())
            data = (dest / "chunks.json").read_bytes()
            if hashlib.sha256(data).hexdigest() != revision:
                raise ValueError("Document changed during benchmark")
            if rebuild:
                from parser import parse
                kind = (dest / "name").read_text().rsplit(".", 1)[-1].lower()
                data = json.dumps(parse((root / name / "content").read_bytes(), kind)).encode()
                (dest / "chunks.json").write_bytes(data)
            count += vectors.index(name, data)["count"]
            if i % 10 == 0:
                print(i, count, "chunks", file=sys.stderr, flush=True)
        ms = round((perf_counter() - start)*1000)
        result = evaluate_advanced.benchmark(None, False, ["auto"])["runs"]["auto"]
        return dict(model=vectors.MODEL, sample=fingerprint, documents=len(docs), chunks=count,
                    indexMs=ms, indexBytes=(Path(tmp) / vectors.DATABASE).stat().st_size,
                    **resources(vectors.MODEL), **result)


def generation(model):
    import agent
    import evaluate_answers
    import evaluate_technical
    from evaluate_advanced import CASES

    study = ["JMM visibility", *evaluate_technical.DEEP_CASES, *evaluate_technical.AGENT_CASES]
    fixture = dict(text=evaluate_answers.PASSAGE, score=1., documentId="test", chunkIndex=0)
    cases = [(q, CASES[q], False) for q in study]
    cases += [(q, ["|".join(map(re.escape, values))] if values else [], True)
              for q, values in evaluate_answers.CASES]
    rows = []
    with runtime.using_model(model):
        # Load with production context size before measuring any timed question.
        body = dict(**runtime.chat_options(), messages=[dict(role="user", content="Hello")],
                    stream=False, options=dict(num_ctx=8192, num_predict=1))
        start = perf_counter()
        with urlopen(Request(runtime.OLLAMA_URL + "/api/chat", data=json.dumps(body).encode(),
                             headers={"Content-Type": "application/json"}), timeout=120) as response:
            json.load(response)
        warm = round((perf_counter()-start)*1000)
        for q, markers, synthetic in cases:
            start = perf_counter()
            calls = []
            with patch.object(vectors, "search", return_value=[fixture]) if synthetic else nullcontext():
                try:
                    result = agent.answer(q, 1 if synthetic else 5, publish=calls.append)
                    text = result.get("answer") or ""
                    if markers:
                        passed = bool(result["sources"]) and all(re.search(m, text, re.I) for m in markers)
                    else:
                        passed = result["status"] == "insufficient_evidence" and not result["sources"]
                except (ValueError, OSError, KeyError, TypeError) as error:
                    passed, result = False, dict(status=type(error).__name__)
            row = dict(question=q, fixture=synthetic, passed=passed, status=result["status"],
                       ms=round((perf_counter()-start)*1000), searches=result.get("searches"),
                       partial=result.get("verification", {}).get("partial", False),
                       modelStages=sum(c.get("stage") in ("plan", "claims", "review", "synthesize") for c in calls))
            rows.append(row)
            print(model, q, row["ms"], passed, file=sys.stderr, flush=True)
    times = [r["ms"] for r in rows]
    return dict(model=model, embedding=vectors.MODEL, warmupMs=warm, **resources(model),
                passed=sum(r["passed"] for r in rows), medianMs=statistics.median(times),
                totalMs=sum(times), cases=rows)


def compare():
    import subprocess
    embeddings = [json.loads(subprocess.check_output([sys.executable, __file__, "embedding"],
                  env=dict(os.environ, EMBED_MODEL=model, BENCH_SOURCE_MODEL=vectors.MODEL))) for model in runtime.MODELS]
    if len({item["sample"] for item in embeddings}) != 1:
        raise ValueError("Library changed between runs")
    return dict(embeddings=embeddings, generation=[generation(m) for m in runtime.CHAT_CHOICES])


if __name__ == "__main__":
    if sys.argv[1:] == ["embedding"]:
        result = embedding()
    elif sys.argv[1:] == ["generation"]:
        result = [generation(m) for m in runtime.CHAT_CHOICES]
    else:
        result = compare()
    print(json.dumps(result, indent=2))
