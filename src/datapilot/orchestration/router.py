"""Intent router: decide whether a question needs SQL, docs, or both, and decompose multi-part questions."""
from __future__ import annotations

import json
import re

from datapilot.llm.gemini_client import GeminiClient
from datapilot.llm.prompts import ROUTER_PROMPT


class Router:
    def __init__(self, client: GeminiClient | None = None):
        self.client = client or GeminiClient()

    def route(self, question: str) -> dict:
        prompt = ROUTER_PROMPT.format(question=question)
        raw = self.client.generate_json(prompt, max_tokens=512)
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        if m:
            raw = m.group(0)
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            data = {"needs_sql": True, "needs_docs": False, "sql_questions": [question], "doc_questions": []}

        needs_sql = bool(data.get("needs_sql", False))
        needs_docs = bool(data.get("needs_docs", False))
        if not needs_sql and not needs_docs:
            needs_docs = True

        sql_qs = data.get("sql_questions", [])
        doc_qs = data.get("doc_questions", [])
        if not isinstance(sql_qs, list):
            sql_qs = [str(sql_qs)] if sql_qs else []
        if not isinstance(doc_qs, list):
            doc_qs = [str(doc_qs)] if doc_qs else []

        if needs_sql and not sql_qs:
            sql_qs = [question]
        if needs_docs and not doc_qs:
            doc_qs = [question]
        if not needs_sql:
            sql_qs = []
        if not needs_docs:
            doc_qs = []

        return {
            "needs_sql": needs_sql,
            "needs_docs": needs_docs,
            "sql_questions": sql_qs,
            "doc_questions": doc_qs,
        }