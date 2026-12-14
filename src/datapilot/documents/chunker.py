"""Split text into overlapping chunks (sentence-aware)."""
from __future__ import annotations

import re


def _sentences(text: str) -> list[str]:
    # Split on sentence boundaries while keeping delimiters.
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p.strip() for p in parts if p.strip()]


def chunk_text(text: str, chunk_size: int = 800, overlap: int = 150) -> list[str]:
    text = (text or "").strip()
    if not text:
        return []
    sentences = _sentences(text)
    chunks: list[str] = []
    current = ""
    for sent in sentences:
        if len(current) + len(sent) + 1 <= chunk_size:
            current = (current + " " + sent).strip() if current else sent
        else:
            if current:
                chunks.append(current)
            # if a single sentence exceeds chunk_size, hard-split it
            if len(sent) > chunk_size:
                start = 0
                while start < len(sent):
                    chunks.append(sent[start:start + chunk_size].strip())
                    start += chunk_size - overlap
            else:
                current = sent
    if current:
        chunks.append(current)

    # Apply overlap by merging tail of previous chunk into next (best-effort)
    if overlap > 0 and len(chunks) > 1:
        merged = [chunks[0]]
        for c in chunks[1:]:
            tail = merged[-1][-overlap:]
            merged.append((tail + " " + c).strip())
        chunks = merged
    return [c for c in chunks if c.strip()]