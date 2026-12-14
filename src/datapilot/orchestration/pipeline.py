"""Orchestrate routing + SQL + document RAG into a combined answer."""
from __future__ import annotations

from typing import Any

from datapilot.config.settings import TOP_K
from datapilot.database.sql_agent import SQLAgent
from datapilot.llm.gemini_client import GeminiClient
from datapilot.llm.prompts import COMBINED_PROMPT, RAG_PROMPT
from datapilot.orchestration.router import Router
from datapilot.retrieval.retriever import retrieve


class Pipeline:
    def __init__(self, client: GeminiClient | None = None):
        self.client = client or GeminiClient()
        self.router = Router(self.client)
        self.sql_agent = SQLAgent(self.client)

    def run(self, question: str) -> dict[str, Any]:
        route = self.router.route(question)
        sql_results = []  # list of dicts from SQLAgent.run
        sql_formatted_list = []
        docs = None

        if route["needs_sql"]:
            for sq in route["sql_questions"]:
                info = self.sql_agent.run(sq)
                sql_results.append({"question": sq, **info})
                if info.get("result"):
                    sql_formatted_list.append(
                        f"Q: {sq}\n{self.sql_agent.format_result(info['result'])}"
                    )

        if route["needs_docs"]:
            all_docs = []
            for dq in route["doc_questions"]:
                all_docs.extend(retrieve(dq, top_k=TOP_K))
            # dedup by text
            seen = set()
            docs = []
            for d in all_docs:
                if d["text"] in seen:
                    continue
                seen.add(d["text"])
                docs.append(d)

        answer = self._build_answer(question, route, sql_results, sql_formatted_list, docs)

        return {
            "question": question,
            "route": route,
            "sql": sql_results[0] if sql_results else None,
            "sql_results": sql_results,
            "sql_formatted": "\n\n".join(sql_formatted_list),
            "docs": docs,
            "answer": answer,
        }

    def _build_answer(self, question, route, sql_results, sql_formatted_list, docs) -> str:
        needs_sql = route["needs_sql"]
        needs_docs = route["needs_docs"]

        if needs_sql and not needs_docs:
            parts = []
            for sr in sql_results:
                if sr.get("error"):
                    parts.append(f"Q: {sr['question']}\nSQL error: {sr['error']}\nQuery:\n```sql\n{sr.get('sql','')}\n```")
                else:
                    parts.append(
                        f"Q: {sr['question']}\n**SQL query:**\n```sql\n{sr.get('sql','')}\n```\n\n**Result:**\n```\n{self.sql_agent.format_result(sr['result'])}\n```"
                    )
            return "\n\n---\n\n".join(parts)

        if needs_docs and not needs_sql:
            context = self._context_from_docs(docs)
            prompt = RAG_PROMPT.format(context=context, question=question)
            return self.client.generate(prompt, temperature=0.2, max_tokens=1024)

        # both
        context = self._context_from_docs(docs)
        sql_result_text = "\n\n".join(sql_formatted_list) if sql_formatted_list else "no result"
        sql_queries = "\n".join(sr.get("sql", "") for sr in sql_results)
        prompt = COMBINED_PROMPT.format(
            sql_result=f"Queries:\n{sql_queries}\n{sql_result_text}",
            context=context,
            question=question,
        )
        return self.client.generate(prompt, temperature=0.2, max_tokens=1024)

    def _context_from_docs(self, docs) -> str:
        if not docs:
            return "(no document context available)"
        parts = []
        for i, d in enumerate(docs, 1):
            parts.append(f"[{i}] Source: {d['source']}\n{d['text']}")
        return "\n\n".join(parts)