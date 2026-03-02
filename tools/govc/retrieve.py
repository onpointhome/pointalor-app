from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sys

import lancedb
import numpy as np

from govc_config import repo_root

# TRACE: ARCH-004
# TRACE: DEC-001
_RAG_DIR = (repo_root / "tools" / "rag").resolve()
if str(_RAG_DIR) not in sys.path:
    sys.path.insert(0, str(_RAG_DIR))

from binding_extract import get_binding_blocks  # type: ignore  # noqa: E402
from embed import get_embedder  # type: ignore  # noqa: E402
from rag_config import TABLE_NAME, VECTORDB_PATH  # type: ignore  # noqa: E402


@dataclass
class RetrievalResult:
    binding_blocks: list[dict[str, str]]
    retrieved_chunks: list[dict[str, str | float]]


def _score_binding_blocks(question: str, blocks: list[dict[str, str]], top_k: int) -> list[dict[str, str]]:
    if not blocks:
        return []
    embedder = get_embedder()
    query = np.array(embedder.encode([question])[0], dtype=np.float32)
    vectors = [np.array(v, dtype=np.float32) for v in embedder.encode(b["binding_text"] for b in blocks)]

    scored: list[tuple[float, int]] = []
    for idx, vec in enumerate(vectors):
        q_norm = np.linalg.norm(query)
        v_norm = np.linalg.norm(vec)
        score = 0.0 if q_norm == 0 or v_norm == 0 else float(np.dot(query, vec) / (q_norm * v_norm))
        scored.append((score, idx))

    scored.sort(key=lambda item: item[0], reverse=True)
    return [blocks[idx] for _, idx in scored[:top_k]]


def _retrieve_chunks(question: str, top_k: int) -> list[dict[str, str | float]]:
    if not VECTORDB_PATH.exists():
        return []
    db = lancedb.connect(str(VECTORDB_PATH))
    table = db.open_table(TABLE_NAME)
    embedder = get_embedder()
    query_embedding = embedder.encode([question])[0]
    rows = table.search(query_embedding).limit(top_k).to_list()

    chunks: list[dict[str, str | float]] = []
    for row in rows:
        chunks.append(
            {
                "file": str(row.get("file_path", "unknown")),
                "heading": str(row.get("heading", "Document")),
                "score": float(1.0 - float(row.get("_distance", 0.0))),
                "text": str(row.get("text", "")),
            }
        )
    return chunks


def retrieve_context(question: str, top_k: int = 8, binding_first: bool = True) -> RetrievalResult:
    bindings = get_binding_blocks()
    selected_bindings = _score_binding_blocks(question, bindings, top_k) if binding_first else []
    chunks = _retrieve_chunks(question, top_k)
    return RetrievalResult(binding_blocks=selected_bindings, retrieved_chunks=chunks)
