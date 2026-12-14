"""FastAPI backend exposing the DataPilot-AI pipeline over HTTP."""
from __future__ import annotations

import os
import sys
from pathlib import Path

# Keep the terminal clean: silence HF/model download progress and warnings.
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from datapilot.config.settings import DATABASE_PATH, DOCUMENTS_DIR
from datapilot.database.connection import connect, get_schema
from datapilot.documents.indexer import INDEX_PROGRESS, index_documents
from datapilot.evaluation.runner import run_evaluation
from datapilot.orchestration.pipeline import Pipeline
from datapilot.retrieval.vector_store import get_client, get_collection

app = FastAPI(title="DataPilot-AI Backend", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Shared pipeline (lazy)
_pipeline: Pipeline | None = None
_index_status: dict[str, Any] = {"running": False, "result": None, "error": None}


def get_pipeline() -> Pipeline:
    global _pipeline
    if _pipeline is None:
        _pipeline = Pipeline()
    return _pipeline


class QueryRequest(BaseModel):
    question: str


class EvalCase(BaseModel):
    question: str
    relevant_sources: list[str] = []


class EvalRequest(BaseModel):
    cases: list[EvalCase]
    top_k: int = 10


class QueryResponse(BaseModel):
    question: str
    answer: str
    sql: str | None = None
    sql_formatted: str | None = None
    sources: list[str] = []
    route: dict[str, Any] | None = None
    error: str | None = None


@app.get("/health")
def health():
    return {"status": "ok"}


# Stub for OpenAI-compatible probes (some tools/extensions ping this endpoint).
# Returning an empty list silences harmless 404 noise in the terminal.
@app.get("/v1/models")
def list_models_stub():
    return {"object": "list", "data": []}


@app.get("/schema")
def schema():
    try:
        conn = connect()
        s = get_schema(conn)
        conn.close()
        return {"schema": s}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/index/status")
def index_status():
    return _index_status


@app.get("/index/progress")
def index_progress():
    return INDEX_PROGRESS


def _run_index(rebuild: bool = True):
    global _index_status
    _index_status = {"running": True, "result": None, "error": None}
    try:
        res = index_documents(DOCUMENTS_DIR, rebuild=rebuild)
        _index_status = {"running": False, "result": res, "error": None}
    except Exception as e:  # noqa: BLE001
        _index_status = {"running": False, "result": None, "error": str(e)}


@app.post("/index")
def trigger_index(rebuild: bool = True):
    if _index_status.get("running"):
        return {"started": False, "message": "indexing already running"}
    _run_index(rebuild=rebuild)
    return {"started": True, "message": "indexing complete", "result": _index_status.get("result")}


@app.get("/index/count")
def index_count():
    try:
        client = get_client()
        col = get_collection(client)
        return {"chunks": col.count()}
    except Exception as e:  # noqa: BLE001
        return {"chunks": 0, "error": str(e)}


@app.post("/evaluate")
def evaluate(req: EvalRequest):
    cases = [c.model_dump() for c in req.cases]
    return run_evaluation(cases, top_k=req.top_k)


@app.post("/query", response_model=QueryResponse)
def query(req: QueryRequest):
    try:
        out = get_pipeline().run(req.question)
    except Exception as e:  # noqa: BLE001
        return QueryResponse(question=req.question, answer="", error=str(e))
    sql = (out.get("sql") or {}).get("sql") if out.get("sql") else None
    sources = sorted({d["source"] for d in (out.get("docs") or [])})
    return QueryResponse(
        question=req.question,
        answer=out.get("answer", ""),
        sql=sql,
        sql_formatted=out.get("sql_formatted"),
        sources=sources,
        route=out.get("route"),
    )