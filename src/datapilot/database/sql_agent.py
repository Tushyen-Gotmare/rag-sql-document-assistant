"""Natural language -> SQL -> execute -> format result."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from datapilot.database.connection import connect, get_schema, is_safe_sql, run_query
from datapilot.llm.gemini_client import GeminiClient
from datapilot.llm.prompts import SQL_GEN_PROMPT


class SQLAgent:
    def __init__(self, client: GeminiClient | None = None):
        self.client = client or GeminiClient()

    def generate_sql(self, question: str, schema: str, extra: str = "") -> str:
        prompt = SQL_GEN_PROMPT.format(schema=schema, question=question, extra=extra)
        raw = self.client.generate(prompt, temperature=0.0, max_tokens=512)
        sql = raw.strip()
        if sql.startswith("```"):
            sql = sql.strip("`").strip()
            if sql.lower().startswith("sql"):
                sql = sql[3:].strip()
        return sql.strip().rstrip(";")

    def run(self, question: str, db_path=None) -> dict[str, Any]:
        conn = connect([Path(db_path)]) if db_path else connect()
        try:
            schema = get_schema(conn)
            sql = self.generate_sql(question, schema)
            ok, reason = is_safe_sql(sql)
            if not ok:
                return {"sql": sql, "error": f"Unsafe SQL: {reason}", "result": None, "schema": schema}
            try:
                result = run_query(conn, sql)
            except Exception as e:  # noqa: BLE001
                retry_sql = self.generate_sql(
                    question, schema,
                    extra=f"Previous SQL failed with error: {e}\nWrite a corrected query."
                )
                sql = retry_sql
                ok, reason = is_safe_sql(sql)
                if not ok:
                    return {"sql": sql, "error": f"Unsafe SQL: {reason}", "result": None, "schema": schema}
                result = run_query(conn, sql)
            return {"sql": sql, "error": None, "result": result, "schema": schema}
        except Exception as e:  # noqa: BLE001
            return {"sql": sql if "sql" in locals() else "", "error": str(e), "result": None, "schema": locals().get("schema", "")}
        finally:
            conn.close()

    def format_result(self, result: dict[str, Any] | None, max_rows: int = 20) -> str:
        if not result:
            return ""
        cols = result.get("columns", [])
        rows = result.get("rows", [])
        if not rows:
            return "No rows returned."
        lines = [" | ".join(cols)]
        lines.append("-" * len(lines[0]))
        for r in rows[:max_rows]:
            lines.append(" | ".join(str(r[c]) for c in cols))
        if len(rows) > max_rows:
            lines.append(f"... ({len(rows) - max_rows} more rows)")
        return "\n".join(lines)