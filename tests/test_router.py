"""Unit tests for the intent router (LLM mocked)."""
from __future__ import annotations

import json

from datapilot.orchestration.router import Router


class FakeClient:
    def __init__(self, payload):
        self.payload = payload

    def generate_json(self, prompt, max_tokens=256):
        return json.dumps(self.payload)


def test_router_decomposes_multi_part():
    payload = {
        "needs_sql": True,
        "needs_docs": False,
        "sql_questions": ["How many customers are in the database?", "How many sales orders were placed in 2025?"],
        "doc_questions": [],
    }
    router = Router(FakeClient(payload))
    out = router.route("How many customers and how many orders in 2025?")
    assert out["needs_sql"] is True
    assert len(out["sql_questions"]) == 2


def test_router_docs_only():
    payload = {"needs_sql": False, "needs_docs": True, "sql_questions": [], "doc_questions": ["Explain leave policy"]}
    router = Router(FakeClient(payload))
    out = router.route("Explain leave policy")
    assert out["needs_docs"] is True
    assert out["sql_questions"] == []