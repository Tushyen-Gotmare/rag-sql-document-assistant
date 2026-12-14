"""Build / rebuild / incrementally update the vector index from the documents folder."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from datapilot.config.settings import CHUNK_OVERLAP, CHUNK_SIZE, DOCUMENTS_DIR, VECTORSTORE_DIR
from datapilot.documents.chunker import chunk_text
from datapilot.documents.loader import list_documents, load_document
from datapilot.retrieval.retriever import invalidate_bm25_cache
from datapilot.retrieval.vector_store import get_store

MANIFEST_PATH = VECTORSTORE_DIR / "manifest.json"

INDEX_PROGRESS: dict = {
    "running": False,
    "total_files": 0,
    "done_files": 0,
    "chunks": 0,
    "errors": [],
    "started_at": None,
    "finished_at": None,
}


def _file_hash(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(65536), b""):
            h.update(block)
    return h.hexdigest()


def _load_manifest() -> dict:
    if MANIFEST_PATH.exists():
        try:
            return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}
    return {}


def _save_manifest(manifest: dict) -> None:
    VECTORSTORE_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def index_documents(docs_dir=None, rebuild: bool = False) -> dict:
    global INDEX_PROGRESS
    docs_dir = Path(docs_dir) if docs_dir else DOCUMENTS_DIR
    files = list_documents(docs_dir)
    store = get_store()
    if rebuild:
        store.reset()
        manifest = {}
    else:
        manifest = _load_manifest()

    INDEX_PROGRESS.clear()
    INDEX_PROGRESS.update({
        "running": True,
        "total_files": len(files),
        "done_files": 0,
        "chunks": 0,
        "errors": [],
        "started_at": datetime.now(timezone.utc).isoformat(),
        "finished_at": None,
    })

    total_chunks = 0
    indexed_files = 0
    skipped_files = 0

    # Remove stale chunks for files that no longer exist
    existing_sources = set(manifest.keys())
    current_sources = {f.name for f in files}
    stale = existing_sources - current_sources
    if stale and not rebuild:
        try:
            store.delete({"source": {"$in": list(stale)}})
        except Exception:  # noqa: BLE001
            pass
        for s in stale:
            manifest.pop(s, None)

    for f in files:
        try:
            fh = _file_hash(f)
        except Exception as e:  # noqa: BLE001
            INDEX_PROGRESS["errors"].append({"file": f.name, "error": str(e)})
            INDEX_PROGRESS["done_files"] += 1
            continue

        # Skip unchanged files (incremental)
        if not rebuild and manifest.get(f.name, {}).get("hash") == fh:
            skipped_files += 1
            INDEX_PROGRESS["done_files"] += 1
            continue

        # Remove old chunks for this file before re-indexing
        if not rebuild:
            try:
                store.delete({"source": f.name})
            except Exception:  # noqa: BLE001
                pass

        try:
            text = load_document(f)
        except Exception as e:  # noqa: BLE001
            INDEX_PROGRESS["errors"].append({"file": f.name, "error": str(e)})
            INDEX_PROGRESS["done_files"] += 1
            continue

        chunks = chunk_text(text, CHUNK_SIZE, CHUNK_OVERLAP)
        if not chunks:
            INDEX_PROGRESS["done_files"] += 1
            continue

        ids = [f"{f.name}::chunk_{i}" for i in range(len(chunks))]
        docs = chunks
        metas = [
            {
                "source": f.name,
                "chunk": i,
                "path": str(f),
                "modified": datetime.fromtimestamp(f.stat().st_mtime).isoformat(),
                "file_type": f.suffix.lower(),
            }
            for i in range(len(chunks))
        ]

        batch = 256
        for i in range(0, len(docs), batch):
            store.add(
                ids=ids[i:i + batch],
                documents=docs[i:i + batch],
                metadatas=metas[i:i + batch],
            )

        indexed_files += 1
        total_chunks += len(chunks)
        manifest[f.name] = {"hash": fh, "chunks": len(chunks), "indexed_at": datetime.now(timezone.utc).isoformat()}
        _save_manifest(manifest)

        INDEX_PROGRESS["done_files"] += 1
        INDEX_PROGRESS["chunks"] = total_chunks

    _save_manifest(manifest)
    INDEX_PROGRESS["running"] = False
    INDEX_PROGRESS["finished_at"] = datetime.now(timezone.utc).isoformat()
    INDEX_PROGRESS["chunks"] = total_chunks
    invalidate_bm25_cache()

    return {"files": indexed_files, "chunks": total_chunks, "skipped": skipped_files, "errors": INDEX_PROGRESS["errors"]}