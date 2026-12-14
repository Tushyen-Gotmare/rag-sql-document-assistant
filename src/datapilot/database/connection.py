"""SQLite connection helpers with read-only enforcement, multi-DB support, and schema introspection."""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import Any

from datapilot.config.settings import DATABASE_DIR, DATABASE_PATH, READ_ONLY_SQL

_FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|alter|create|attach|detach|pragma|replace|truncate|grant|revoke)\b",
    re.IGNORECASE,
)

DB_SUFFIXES = {".db", ".sqlite", ".sqlite3"}


def discover_databases() -> list[Path]:
    """Discover all SQLite databases in DATABASE_DIR (or fall back to DATABASE_PATH)."""
    folder = DATABASE_DIR
    if folder.is_file():
        folder = folder.parent
    if not folder.exists():
        folder = DATABASE_PATH.parent
    dbs = []
    if folder.exists():
        dbs = sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in DB_SUFFIXES)
    if not dbs and DATABASE_PATH.exists():
        dbs = [DATABASE_PATH]
    return dbs


def connect(db_paths: list[Path] | None = None) -> sqlite3.Connection:
    if db_paths is None:
        db_paths = discover_databases()
    if not db_paths:
        raise FileNotFoundError(f"No SQLite databases found in {DATABASE_DIR}")
    first = db_paths[0]
    if READ_ONLY_SQL:
        uri = f"file:{first.as_posix()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True)
    else:
        conn = sqlite3.connect(str(first))
    conn.row_factory = sqlite3.Row
    if READ_ONLY_SQL:
        try:
            conn.execute("PRAGMA query_only = ON")
        except sqlite3.Error:
            pass
    # Attach the rest as db2, db3, ...
    for i, p in enumerate(db_paths[1:], start=2):
        alias = f"db{i}"
        if READ_ONLY_SQL:
            conn.execute(f"ATTACH DATABASE 'file:{p.as_posix()}?mode=ro' AS {alias}")
        else:
            conn.execute(f"ATTACH DATABASE '{p.as_posix()}' AS {alias}")
    return conn


def is_safe_sql(sql: str) -> tuple[bool, str]:
    s = sql.strip()
    if not s:
        return False, "empty query"
    if ";" in s.rstrip(";"):
        return False, "multiple statements not allowed"
    s = s.rstrip(";").strip()
    low = s.lower()
    if not (low.startswith("select") or low.startswith("with")):
        return False, "only SELECT/WITH queries allowed"
    if _FORBIDDEN.search(s):
        return False, "forbidden keyword detected"
    return True, ""


def get_schema(conn: sqlite3.Connection) -> str:
    lines = []
    db_rows = conn.execute("PRAGMA database_list").fetchall()
    for dbrow in db_rows:
        alias = dbrow["name"]
        if alias == "temp":
            continue
        tables = conn.execute(
            f"SELECT name, sql FROM {alias}.sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
        if not tables:
            continue
        lines.append(f"Database: {alias}")
        for t in tables:
            tname = t["name"]
            ref = tname if alias == "main" else f"{alias}.{tname}"
            lines.append(f"  Table: {ref}")
            cols = conn.execute(f'PRAGMA {alias}.table_info("{tname}")').fetchall()
            for c in cols:
                lines.append(f"    - {c['name']} ({c['type']}){' PK' if c['pk'] else ''}")
            try:
                cnt = conn.execute(f'SELECT COUNT(*) FROM "{alias}"."{tname}"').fetchone()[0]
                lines.append(f"    rows: {cnt}")
            except sqlite3.Error:
                pass
            lines.append("")
        views = conn.execute(
            f"SELECT name, sql FROM {alias}.sqlite_master WHERE type='view'"
        ).fetchall()
        for v in views:
            lines.append(f"  View ({alias}): {v['name']}")
            lines.append(f"    sql: {v['sql']}")
            lines.append("")
    return "\n".join(lines).strip()


def run_query(conn: sqlite3.Connection, sql: str) -> dict[str, Any]:
    ok, reason = is_safe_sql(sql)
    if not ok:
        raise ValueError(f"Unsafe SQL: {reason}")
    cur = conn.execute(sql)
    cols = [d[0] for d in cur.description] if cur.description else []
    rows = [dict(r) for r in cur.fetchall()]
    return {"columns": cols, "rows": rows, "row_count": len(rows)}