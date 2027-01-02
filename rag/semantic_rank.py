"""Local CPU-only cross-encoder. No model download or inference in the default stack."""
from contextlib import contextmanager
from contextvars import ContextVar
import hashlib
import logging
import os
from pathlib import Path
from threading import Lock

import ranking
import retrieval

WINDOW = 12
LOCAL = os.environ.get("LOCAL_SEMANTIC_RANK") == "1"
_override = ContextVar("semantic_rank", default=None)
_lock = Lock()
_local = None


def encoder():
    import numpy as np
    import onnxruntime as ort
    from tokenizers import Tokenizer

    for name, digest in {"int8.onnx": "3573b6b9593cb2f75987a31815d409ca3dd8808629118fd20451bb1a5d90cec7",
                         "tokenizer.json": "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66"}.items():
        if hashlib.sha256((Path("/model")/name).read_bytes()).hexdigest() != digest:
            raise ValueError("Unexpected model file: " + name)
    tokenizer = Tokenizer.from_file("/model/tokenizer.json")
    tokenizer.enable_truncation(max_length=512)
    tokenizer.enable_padding()
    options = ort.SessionOptions()
    options.intra_op_num_threads = 3
    model = ort.InferenceSession("/model/int8.onnx", options, providers=["CPUExecutionProvider"])

    def order(query, hits):
        scores = []
        for i in range(0, len(hits), 4):
            batch = tokenizer.encode_batch([(query, h["text"]) for h in hits[i:i+4]])
            inputs = {name: np.array([getattr(row, attr) for row in batch], dtype=np.int64)
                      for name, attr in (("input_ids", "ids"), ("attention_mask", "attention_mask"),
                                         ("token_type_ids", "type_ids"))}
            scores.extend(model.run(None, {x.name: inputs[x.name] for x in model.get_inputs()})[0].reshape(-1))
        if len(scores) != len(hits) or not np.isfinite(scores).all():
            raise ValueError("Invalid cross-encoder scores")
        for hit, value in zip(hits, scores):
            if "scores" in hit:
                hit["scores"]["reranker"] = float(value)
        return [h for _, h in sorted(zip(scores, hits), key=lambda p: p[0], reverse=True)]
    return order


@contextmanager
def enabled(observe=None):
    """Load eagerly and fail loudly for evaluation. Do not report fallback as model performance."""
    token = _override.set((encoder(), observe))
    try:
        yield
    finally:
        _override.reset(token)


def active(query):
    return (LOCAL or _override.get() is not None) and not (
        retrieval.rerank.URL or "\n" in query or ranking.identifiers(query))


def prioritize(query, rows, order, observe=None):
    """Reorder eligible Markdown slots only and defer near duplicates without losing them."""
    if len(rows) < 2 or any(h.get("structure") for h in rows):
        return rows
    indices = [i for i, h in enumerate(rows[:WINDOW])
               if h.get("filename", "").lower().endswith(".md")
               and ranking.evidence(query, h) in ranking.ACCEPTED]
    if len(indices) < 2:
        return rows
    selected = [rows[i] for i in indices]
    # Preserve a verified exact definition, including its source location.
    pinned = indices[0] == 0 and bool(ranking.extract(query, selected[0])[0])
    ranked = order(query, selected)
    if pinned:
        ranked = [selected[0]] + [h for h in ranked if h is not selected[0]]
    distinct, repeats = [], []
    for h in ranked:
        duplicate = any(retrieval.compatible(h["text"], old["text"]) for old in distinct)
        (repeats if duplicate else distinct).append(h)
    result = list(rows)
    for i, h in zip(indices, distinct+repeats, strict=True):
        result[i] = h
    if observe:
        raw = list(rows)
        for i, h in zip(indices, ranked, strict=True):
            raw[i] = h
        observe(rows, raw, result)
    return result


def apply(query, rows):
    global _local
    scorer = _override.get()
    if scorer is not None:
        return prioritize(query, rows, *scorer)
    with _lock:
        try:
            if _local is None:
                _local = encoder()
            return prioritize(query, rows, _local)
        except Exception:
            logging.warning("Local cross-encoder unavailable, preserving passage order")
            return rows
