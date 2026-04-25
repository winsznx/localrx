"""
LocalRx — CLI ingestion script.

Loads CSV data, generates embeddings, and upserts to Actian VectorAI DB.

Run:
    .venv/bin/python scripts/ingest.py
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from actian_vectorai import VectorAIClient
from sentence_transformers import SentenceTransformer

from app.config import settings
from app.ingest import ingest_all


def main() -> int:
    print(f"Loading model: {settings.embedding_model}")
    t0 = time.perf_counter()
    model = SentenceTransformer(settings.embedding_model)
    print(f"Model loaded in {time.perf_counter() - t0:.1f}s (dim={model.get_sentence_embedding_dimension()})\n")

    server = f"{settings.vectorai_host}:{settings.vectorai_port}"
    print(f"Connecting to VectorAI DB at {server}")

    with VectorAIClient(server) as client:
        info = client.health_check()
        print(f"Server: {info.get('title')} — {info.get('version')}\n")

        total = ingest_all(client, model, verbose=True)

    print(f"\nDone — {total} records ingested.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
