"""Retrieval evaluation metrics."""
from __future__ import annotations

import math
from typing import Iterable


def recall_at_k(retrieved: list[str], relevant: set[str], k: int) -> float:
    if not relevant:
        return 0.0
    top = retrieved[:k]
    hits = len(set(top) & relevant)
    return hits / len(relevant)


def precision_at_k(retrieved: list[str], relevant: set[str], k: int) -> float:
    top = retrieved[:k]
    if not top:
        return 0.0
    return len(set(top) & relevant) / len(top)


def mrr(retrieved: list[str], relevant: set[str]) -> float:
    for i, r in enumerate(retrieved, start=1):
        if r in relevant:
            return 1.0 / i
    return 0.0


def ndcg_at_k(retrieved: list[str], relevant: set[str], k: int) -> float:
    dcg = 0.0
    for i, r in enumerate(retrieved[:k], start=1):
        if r in relevant:
            dcg += 1.0 / math.log2(i + 1)
    # ideal dcg
    ideal = sum(1.0 / math.log2(i + 1) for i in range(1, min(len(relevant), k) + 1))
    return dcg / ideal if ideal > 0 else 0.0


def aggregate(cases: Iterable[dict]) -> dict:
    ks = [1, 3, 5, 10]
    acc = {f"recall@{k}": [] for k in ks}
    acc.update({f"precision@{k}": [] for k in ks})
    acc.update({f"ndcg@{k}": [] for k in ks})
    mrrs = []
    for c in cases:
        retrieved = c["retrieved"]
        relevant = set(c["relevant"])
        mrrs.append(mrr(retrieved, relevant))
        for k in ks:
            acc[f"recall@{k}"].append(recall_at_k(retrieved, relevant, k))
            acc[f"precision@{k}"].append(precision_at_k(retrieved, relevant, k))
            acc[f"ndcg@{k}"].append(ndcg_at_k(retrieved, relevant, k))
    out = {"mrr": sum(mrrs) / len(mrrs) if mrrs else 0.0}
    for key, vals in acc.items():
        out[key] = sum(vals) / len(vals) if vals else 0.0
    out["num_cases"] = len(list(cases)) if not isinstance(cases, list) else len(cases)
    return out