"""Retrieval smoke tests against the real document corpus."""
from __future__ import annotations

import pytest

from datapilot.documents.indexer import index_documents
from datapilot.retrieval.retriever import retrieve


@pytest.fixture(scope="module", autouse=True)
def _ensure_index():
    index_documents(rebuild=False)


def test_hybrid_retrieval_returns_relevant_docs():
    hits = retrieve("defective product delayed delivery disputed invoice", top_k=8)
    assert len(hits) > 0
    terms = {"defect", "delivery", "invoice", "dispute", "support"}
    text_blob = " ".join(h["text"].lower() for h in hits)
    assert any(t in text_blob for t in terms)
    assert all(h.get("source") for h in hits)


def test_retrieval_source_dedup():
    hits = retrieve("product defect review", top_k=8)
    sources = [h["source"] for h in hits]
    # no source should appear more than twice
    from collections import Counter
    c = Counter(sources)
    assert all(v <= 2 for v in c.values())