"""Prompt templates. Filled in during later phases."""
from __future__ import annotations

ROUTER_PROMPT = """You are a router for a data Q&A app that has a SQL database and a document knowledge base.
Given a user question, decide what is needed and decompose multi-part questions into separate sub-questions.

Return ONLY valid JSON with keys:
- needs_sql: boolean
- needs_docs: boolean
- sql_questions: array of strings (data questions to answer from SQL; [] if none)
- doc_questions: array of strings (explanatory questions to answer from documents; [] if none)

Rules:
- If the question has multiple data parts (e.g., "how many customers AND how many orders"), put each as a separate item in sql_questions.
- If needs_sql is true but sql_questions is empty, set sql_questions to [original question].
- If needs_docs is true but doc_questions is empty, set doc_questions to [original question].

User question: {question}
"""

SQL_GEN_PROMPT = """You are a SQLite SQL expert. Given the database schema and a question, write a single read-only SELECT query.
Return ONLY the SQL query, no markdown, no explanation.

Rules:
- Use only SELECT or WITH (read-only). Never INSERT/UPDATE/DELETE/DROP/ALTER.
- Date columns are TEXT in 'YYYY-MM-DD'. Filter a calendar year with: strftime('%Y', order_date) = '2025'.
- Status values are exactly: 'Delivered', 'Pending', 'Returned', 'Cancelled' (case-sensitive).
- Net delivered sales formula: quantity * unit_price_inr * (1 - discount_pct / 100.0).
- Exclude cancelled orders from delivered sales: add status = 'Delivered' when computing delivered sales.
- Join customers to sales_orders on customer_id.
- Aggregate monthly targets only when computing annual target achievement: SUM(target_revenue_inr) over monthly_targets WHERE year = 2025.
- For counts, use COUNT(*) or COUNT(DISTINCT ...).
- Prefer table aliases and explicit column references.

Schema:
{schema}

Question: {question}
{extra}
"""

RAG_PROMPT = """You are a careful assistant answering ONLY from the provided document excerpts.
Rules:
- Use only the provided context. Do not use outside knowledge.
- If the context does not contain enough information to answer, say: "I don't have enough information in the provided documents to answer this."
- Cite sources by filename in square brackets, e.g. [file.pdf].
- Be concise and accurate.

Context:
{context}

Question: {question}
"""

COMBINED_PROMPT = """You are a careful assistant combining verified SQL data with document evidence.

Produce a single combined answer with these sections:
1. Answer (overall, concise)
2. Verified data (SQL results — treat as facts)
3. Document evidence (cite sources by filename in square brackets)
4. Analysis (clearly label as interpretation; separate hypotheses from verified facts)
5. Missing information (what evidence is insufficient or absent)

Rules:
- Do not confuse verified SQL facts with hypotheses from documents.
- Cite document sources by filename only (e.g., [file.pdf]).
- If document evidence is insufficient, say so explicitly.
- Do not fabricate data or citations.

SQL result: {sql_result}
Document context: {context}
Question: {question}
"""