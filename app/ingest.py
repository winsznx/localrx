"""
LocalRx — Shared ingestion logic.

Used by scripts/ingest.py (CLI) and by the FastAPI lifespan (auto-ingest).
"""

from __future__ import annotations

import csv
import time
from pathlib import Path
from typing import Any

from actian_vectorai import (
    Distance,
    PointStruct,
    VectorAIClient,
    VectorParams,
)
from sentence_transformers import SentenceTransformer

from app.config import settings

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

COLLECTIONS: dict[str, Path] = {
    settings.vectorai_collection_drugs:        DATA_DIR / "drugs.csv",
    settings.vectorai_collection_guidelines:   DATA_DIR / "guidelines.csv",
    settings.vectorai_collection_conditions:   DATA_DIR / "conditions.csv",
    settings.vectorai_collection_interactions: DATA_DIR / "interactions.csv",
}

EMBED_FIELDS = ["title", "summary", "content_body", "keywords"]
NUMERIC_PAYLOAD_FIELDS = {"formulary_tier"}


def _load_csv(path: Path) -> list[dict[str, str]]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _build_embed_text(record: dict[str, str]) -> str:
    return " ".join(record.get(f, "") for f in EMBED_FIELDS if record.get(f))


def _build_payload(record: dict[str, str]) -> dict[str, Any]:
    payload: dict[str, Any] = {}
    for key, value in record.items():
        if key == "id":
            payload["source_id"] = value
            continue
        if key in NUMERIC_PAYLOAD_FIELDS and value.isdigit():
            payload[key] = int(value)
        else:
            payload[key] = value
    return payload


def _point_id(source_id: str) -> int:
    return int(source_id.rsplit("_", 1)[-1])


def _ensure_collection(client: VectorAIClient, name: str, dim: int) -> None:
    if client.collections.exists(name):
        client.collections.delete(name)
    client.collections.create(
        name,
        vectors_config=VectorParams(size=dim, distance=Distance.Cosine),
    )


def collections_populated(client: VectorAIClient) -> bool:
    """Return True if ALL collections exist and have records."""
    for name in COLLECTIONS:
        if not client.collections.exists(name):
            return False
        if client.points.count(name) == 0:
            return False
    return True


def ingest_all(
    client: VectorAIClient,
    model: SentenceTransformer,
    *,
    verbose: bool = True,
) -> int:
    """Embed and upsert all CSV data. Returns total records ingested."""
    dim = model.get_sentence_embedding_dimension()
    total = 0

    for collection, csv_path in COLLECTIONS.items():
        if not csv_path.exists():
            if verbose:
                print(f"SKIP {collection}: {csv_path} not found")
            continue

        records = _load_csv(csv_path)
        if verbose:
            print(f"[{collection}] {len(records)} records from {csv_path.name}")

        _ensure_collection(client, collection, dim)

        texts = [_build_embed_text(r) for r in records]
        t0 = time.perf_counter()
        vectors = model.encode(texts, show_progress_bar=False, normalize_embeddings=True)
        embed_ms = (time.perf_counter() - t0) * 1000

        points = [
            PointStruct(
                id=_point_id(r["id"]),
                vector=v.tolist(),
                payload=_build_payload(r),
            )
            for r, v in zip(records, vectors)
        ]

        client.points.upsert(collection, points)
        count = client.points.count(collection)
        if verbose:
            print(f"  {count} points indexed ({embed_ms:.0f}ms embed)")

        total += len(records)

    return total
