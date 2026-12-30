"""Optional local cross-encoder using a Jina-compatible rerank endpoint."""
import json
import logging
import math
import os
from http.client import HTTPException
from urllib.request import Request, urlopen

URL = os.getenv("RERANK_URL", "").strip()
MODEL = os.getenv("RERANK_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2")


def order(query, rows):
    if not URL or len(rows) < 2:
        return rows
    payload = dict(model=MODEL, query=query, documents=[r["text"] for r in rows], top_n=len(rows))
    try:
        request = Request(URL, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
        with urlopen(request, timeout=3) as response:
            results = json.load(response)["results"]
        scores = {}
        for item in results:
            i, score = item["index"], item["relevance_score"]
            if type(i) is not int or type(score) not in (int, float) or not math.isfinite(score):
                raise ValueError()
            scores[i] = score
        if len(results) != len(rows) or set(scores) != set(range(len(rows))):
            raise ValueError()
        for i, row in enumerate(rows):
            if "scores" in row:
                row["scores"]["reranker"] = scores[i]
        return [rows[i] for i in sorted(range(len(rows)), key=scores.get, reverse=True)]
    except (OSError, HTTPException, ValueError, TypeError, KeyError, OverflowError):
        logging.warning("Reranker unavailable or invalid response, retaining hybrid ranking")
        return rows
