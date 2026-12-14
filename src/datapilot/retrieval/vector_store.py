"""Vector store abstraction supporting ChromaDB (local) and Qdrant (cloud)."""
from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import Any, Protocol

from datapilot.config.settings import (
    QDRANT_API_KEY,
    QDRANT_COLLECTION,
    QDRANT_URL,
    VECTOR_STORE,
    VECTORSTORE_DIR,
)

EMBED_MODEL = "all-MiniLM-L6-v2"
EMBED_DIM = 384


class VectorStore(Protocol):
    def count(self) -> int: ...
    def add(self, ids: list[str], documents: list[str], metadatas: list[dict]) -> None: ...
    def delete(self, where: dict) -> None: ...
    def query(self, query_text: str, top_k: int) -> list[dict[str, Any]]: ...
    def get_all(self) -> list[dict[str, Any]]: ...
    def reset(self) -> None: ...


# ---------- ChromaDB ----------
def _chroma():
    import chromadb
    from chromadb.utils import embedding_functions

    persist_dir = Path(VECTORSTORE_DIR)
    persist_dir.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(persist_dir))
    ef = embedding_functions.SentenceTransformerEmbeddingFunction(model_name=EMBED_MODEL)
    collection = client.get_or_create_collection(name="documents", embedding_function=ef)
    return client, collection, ef


class ChromaStore:
    def __init__(self):
        self.client, self.collection, self.ef = _chroma()

    def count(self) -> int:
        return self.collection.count()

    def add(self, ids, documents, metadatas):
        batch = 256
        for i in range(0, len(documents), batch):
            self.collection.add(
                ids=ids[i:i + batch],
                documents=documents[i:i + batch],
                metadatas=metadatas[i:i + batch],
            )

    def delete(self, where: dict):
        try:
            self.collection.delete(where=where)
        except Exception:  # noqa: BLE001
            pass

    def get_all(self):
        if self.collection.count() == 0:
            return []
        res = self.collection.get(include=["documents", "metadatas"])
        out = []
        for i, d in enumerate(res.get("documents", [])):
            m = (res.get("metadatas") or [None])[i] if res.get("metadatas") else {}
            out.append({"id": res.get("ids", [None])[i], "text": d, "metadata": m or {}})
        return out

    def query(self, query_text, top_k):
        if self.collection.count() == 0:
            return []
        res = self.collection.query(query_texts=[query_text], n_results=top_k)
        out = []
        docs = res.get("documents", [[]])[0]
        metas = res.get("metadatas", [[]])[0]
        dists = res.get("distances", [[]])[0]
        ids = res.get("ids", [[]])[0]
        for d, m, dist, i in zip(docs, metas, dists, ids):
            out.append({"id": i, "text": d, "metadata": m or {}, "distance": dist})
        return out

    def reset(self):
        try:
            self.client.delete_collection("documents")
        except Exception:  # noqa: BLE001
            pass
        self.client, self.collection, self.ef = _chroma()


# ---------- Qdrant ----------
class QdrantStore:
    def __init__(self):
        from qdrant_client import QdrantClient
        from qdrant_client.models import Distance, VectorParams

        if not QDRANT_URL or not QDRANT_API_KEY:
            raise RuntimeError("QDRANT_URL and QDRANT_API_KEY must be set for qdrant store")
        self.client = QdrantClient(url=QDRANT_URL, api_key=QDRANT_API_KEY)
        self.collection = QDRANT_COLLECTION
        # ensure collection exists
        existing = [c.name for c in self.client.get_collections().collections]
        if self.collection not in existing:
            self.client.create_collection(
                collection_name=self.collection,
                vectors_config=VectorParams(size=EMBED_DIM, distance=Distance.COSINE),
            )
        # embedding function (lazy)
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(EMBED_MODEL)

    def _embed(self, texts):
        return self.model.encode(texts, show_progress_bar=False).tolist()

    def count(self) -> int:
        info = self.client.get_collection(self.collection)
        return info.points_count or 0

    def add(self, ids, documents, metadatas):
        from qdrant_client.models import PointStruct

        vectors = self._embed(documents)
        points = [
            PointStruct(id=abs(hash(i)) % (2**63), vector=v, payload={"text": d, "metadata": m, "orig_id": i})
            for i, (v, d, m) in enumerate(zip(vectors, documents, metadatas))
        ]
        # Use deterministic ids via enumerate offset? Better use uuid. Use incremental.
        import uuid

        points = []
        for i, (v, d, m) in enumerate(zip(vectors, documents, metadatas)):
            points.append(PointStruct(id=str(uuid.uuid5(uuid.NAMESPACE_DNS, ids[i])), vector=v, payload={"text": d, "metadata": m, "orig_id": ids[i]}))
        self.client.upsert(collection_name=self.collection, points=points)

    def delete(self, where: dict):
        from qdrant_client.models import FieldCondition, Filter, MatchValue

        # where like {"source": "file.pdf"}
        conditions = [FieldCondition(key=f"metadata.{k}", match=MatchValue(value=v)) for k, v in where.items()]
        self.client.delete(collection_name=self.collection, points_selector=Filter(must=conditions))

    def get_all(self):
        out = []
        offset = None
        while True:
            res, offset = self.client.scroll(collection_name=self.collection, limit=256, offset=offset, with_payload=True, with_vectors=False)
            for r in res:
                payload = r.payload or {}
                out.append({"id": payload.get("orig_id"), "text": payload.get("text", ""), "metadata": payload.get("metadata", {})})
            if offset is None:
                break
        return out

    def query(self, query_text, top_k):
        vec = self._embed([query_text])[0]
        res = self.client.query_points(collection_name=self.collection, query=vec, limit=top_k)
        out = []
        for r in res.points:
            payload = r.payload or {}
            out.append({"id": payload.get("orig_id"), "text": payload.get("text", ""), "metadata": payload.get("metadata", {}), "distance": 1 - (r.score or 0)})
        return out

    def reset(self):
        try:
            self.client.delete_collection(self.collection)
        except Exception:  # noqa: BLE001
            pass
        from qdrant_client.models import Distance, VectorParams

        self.client.create_collection(collection_name=self.collection, vectors_config=VectorParams(size=EMBED_DIM, distance=Distance.COSINE))


_store_cache: VectorStore | None = None
_STORE_LOCK = threading.Lock()


def get_store() -> VectorStore:
    global _store_cache
    with _STORE_LOCK:
        if _store_cache is not None:
            return _store_cache
        if VECTOR_STORE == "qdrant":
            _store_cache = QdrantStore()
        else:
            _store_cache = ChromaStore()
        return _store_cache


# Backward-compatible helpers
def get_client():
    return get_store()


def get_collection(client):
    return client