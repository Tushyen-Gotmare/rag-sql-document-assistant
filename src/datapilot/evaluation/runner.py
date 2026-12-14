"""Run retrieval evaluation over a set of cases."""
from __future__ import annotations

from typing import Any

from datapilot.retrieval.retriever import retrieve


def run_evaluation(cases: list[dict[str, Any]], top_k: int = 10) -> dict[str, Any]:
    results = []
    for case in cases:
        q = case["question"]
        relevant = set(case.get("relevant_sources", []))
        hits = retrieve(q, top_k=top_k)
        retrieved_sources = [h["source"] for h in hits]
        results.append({"question": q, "retrieved": retrieved_sources, "relevant": relevant})
    from datapilot.evaluation.metrics import aggregate

    agg = aggregate(results)
    agg["details"] = results
    return agg