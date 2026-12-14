"""Hybrid retrieval (dense + BM25) with cross-encoder reranking."""
from __future__ import annotations

import os

os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")

import threading
from typing import Any

from datapilot.config.settings import TOP_K
from datapilot.retrieval.vector_store import get_store

_BM25_CACHE: dict = {"corpus": None, "bm25": None, "docs": None}
_RERANKER = None
_RERANKER_DISABLED = False
_RERANKER_LOCK = threading.Lock()
_LOCK = threading.Lock()


def _build_bm25():
    global _BM25_CACHE
    store = get_store()
    docs = store.get_all()
    if not docs:
        _BM25_CACHE = {"corpus": [], "bm25": None, "docs": []}
        return
    from rank_bm25 import BM25Okapi

    tokenized = [d["text"].lower().split() for d in docs]
    _BM25_CACHE = {"corpus": tokenized, "bm25": BM25Okapi(tokenized), "docs": docs}


def invalidate_bm25_cache():
    global _BM25_CACHE
    with _LOCK:
        _BM25_CACHE = {"corpus": None, "bm25": None, "docs": None}


def _ensure_bm25():
    with _LOCK:
        if _BM25_CACHE["docs"] is None:
            _build_bm25()


def _rrf(dense_hits, bm25_hits, k: int = 60) -> list[dict]:
    scores: dict[str, float] = {}
    docmap: dict[str, dict] = {}
    for rank, h in enumerate(dense_hits):
        key = h.get("id") or h["text"]
        scores[key] = scores.get(key, 0) + 1.0 / (k + rank + 1)
        docmap[key] = h
    for rank, h in enumerate(bm25_hits):
        key = h.get("id") or h["text"]
        scores[key] = scores.get(key, 0) + 1.0 / (k + rank + 1)
        if key not in docmap:
            docmap[key] = h
    ordered = sorted(scores.keys(), key=lambda x: scores[x], reverse=True)
    return [docmap[x] for x in ordered]


def retrieve(query: str, top_k: int = TOP_K) -> list[dict[str, Any]]:
    store = get_store()
    if store.count() == 0:
        return []

    # Dense
    dense = store.query(query, top_k * 4)

    # BM25
    _ensure_bm25()
    bm25_hits = []
    if _BM25_CACHE.get("bm25") is not None:
        tokens = query.lower().split()
        scores = _BM25_CACHE["bm25"].get_scores(tokens)
        ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[: top_k * 4]
        for i in ranked:
            d = _BM25_CACHE["docs"][i]
            bm25_hits.append({"id": d["id"], "text": d["text"], "metadata": d["metadata"], "distance": 0.0})

    merged = _rrf(dense, bm25_hits)[: top_k * 4]

    # Rerank with cross-encoder if available (cached)
    global _RERANKER, _RERANKER_DISABLED
    if _RERANKER_DISABLED:
        pass
    else:
        try:
            with _RERANKER_LOCK:
                if _RERANKER is None:
                    from sentence_transformers import CrossEncoder

                    _RERANKER = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2", local_files_only=True)
            pairs = [(query, h["text"]) for h in merged]
            ce_scores = _RERANKER.predict(pairs)
            for h, s in zip(merged, ce_scores):
                h["_ce"] = float(s)
            merged.sort(key=lambda x: x.get("_ce", 0), reverse=True)
        except Exception:  # noqa: BLE001
            _RERANKER_DISABLED = True
            _RERANKER = None

    # Source-level dedup: max 2 chunks per source
    out = []
    per_source: dict[str, int] = {}
    for h in merged:
        m = h.get("metadata") or {}
        src = m.get("source", "")
        if per_source.get(src, 0) >= 2:
            continue
        per_source[src] = per_source.get(src, 0) + 1
        out.append({"text": h["text"], "source": src, "distance": h.get("distance", 0.0)})
        if len(out) >= top_k:
            break
    return out