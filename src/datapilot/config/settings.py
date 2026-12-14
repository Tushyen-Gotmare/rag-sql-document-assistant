"""Central configuration loaded from environment / .env."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# Project root = parent of config/
ROOT_DIR = Path(__file__).resolve().parents[3]
load_dotenv(ROOT_DIR / ".env")

def _path(env_key: str, default: str) -> Path:
    p = Path(os.getenv(env_key, default))
    if not p.is_absolute():
        p = ROOT_DIR / p
    return p

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

DOCUMENTS_DIR = _path("DOCUMENTS_DIR", "data/documents")
DATABASE_PATH = _path("DATABASE_PATH", "data/database/sql.db")
DATABASE_DIR = _path("DATABASE_DIR", "data/database")
VECTORSTORE_DIR = _path("VECTORSTORE_DIR", "vectorstore")
VECTOR_STORE = os.getenv("VECTOR_STORE", "chroma")  # chroma | qdrant
QDRANT_URL = os.getenv("QDRANT_URL", "")
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY", "")
QDRANT_COLLECTION = os.getenv("QDRANT_COLLECTION", "datapilot")

CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "800"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "150"))
TOP_K = int(os.getenv("TOP_K", "5"))

GEMINI_RPM = int(os.getenv("GEMINI_RPM", "12"))
GEMINI_RPD = int(os.getenv("GEMINI_RPD", "1200"))

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

# Safety
READ_ONLY_SQL = True