"""
LocalRx — VectorAI DB smoke test.

Exercises the SDK against a running VectorAI DB container:
  1. Connect + health check
  2. Create a test collection (384-dim cosine)
  3. Upsert 3 dummy records with embeddings + medical-style metadata
  4. Run a plain vector search
  5. Run a search with a metadata filter (category == "antibiotic")
  6. Run two searches and fuse with client-side RRF
  7. Delete the collection

Run:
  .venv/bin/python scripts/smoke_test.py
"""

from __future__ import annotations

import random
import sys
import time

from actian_vectorai import (
    Distance,
    Field,
    FilterBuilder,
    PointStruct,
    VectorAIClient,
    VectorParams,
    reciprocal_rank_fusion,
)

SERVER = "localhost:50051"
COLLECTION = "smoke_test_localrx"
DIM = 384


def fake_embedding(seed_text: str, dim: int = DIM) -> list[float]:
    rng = random.Random(hash(seed_text) % (2**32))
    vec = [rng.gauss(0, 1) for _ in range(dim)]
    norm = sum(x * x for x in vec) ** 0.5
    return [x / norm for x in vec]


def section(title: str) -> None:
    print(f"\n{'=' * 66}\n{title}\n{'=' * 66}")


def main() -> int:
    section("1. Connect + health check")
    with VectorAIClient(SERVER) as client:
        info = client.health_check()
        print(f"  Connected to {info}")

        section("2. Create collection")
        if client.collections.exists(COLLECTION):
            client.collections.delete(COLLECTION)
        client.collections.create(
            COLLECTION,
            vectors_config=VectorParams(size=DIM, distance=Distance.Cosine),
        )
        print(f"  Created '{COLLECTION}' (dim={DIM}, distance=Cosine)")

        section("3. Upsert 3 dummy records")
        records = [
            {
                "id": 1,
                "text": "amoxicillin penicillin antibiotic infection bacterial pneumonia",
                "payload": {
                    "title": "Amoxicillin",
                    "category": "antibiotic",
                    "risk_level": "low",
                    "age_group": "all",
                },
            },
            {
                "id": 2,
                "text": "paracetamol acetaminophen fever pain headache analgesic antipyretic",
                "payload": {
                    "title": "Paracetamol",
                    "category": "analgesic",
                    "risk_level": "low",
                    "age_group": "all",
                },
            },
            {
                "id": 3,
                "text": "morphine opioid severe pain cancer palliative analgesic controlled",
                "payload": {
                    "title": "Morphine",
                    "category": "opioid",
                    "risk_level": "high",
                    "age_group": "adult",
                },
            },
        ]
        points = [
            PointStruct(id=r["id"], vector=fake_embedding(r["text"]), payload=r["payload"])
            for r in records
        ]
        client.points.upsert(COLLECTION, points)
        count = client.points.count(COLLECTION)
        print(f"  Upserted {len(points)} points. Collection count = {count}")

        section("4. Plain vector search")
        query_text = "antibiotic bacterial infection treatment"
        t0 = time.perf_counter()
        results = client.points.search(
            COLLECTION,
            vector=fake_embedding(query_text),
            limit=5,
            with_payload=True,
        )
        elapsed = (time.perf_counter() - t0) * 1000
        print(f"  Query: '{query_text}'  ({elapsed:.1f} ms)")
        for r in results:
            print(f"    id={r.id}  score={r.score:.4f}  title={r.payload.get('title')}  category={r.payload.get('category')}")

        section("5. Filtered search (category == 'antibiotic')")
        f = FilterBuilder().must(Field("category").eq("antibiotic")).build()
        t0 = time.perf_counter()
        filtered = client.points.search(
            COLLECTION,
            vector=fake_embedding(query_text),
            limit=5,
            filter=f,
            with_payload=True,
        )
        elapsed = (time.perf_counter() - t0) * 1000
        print(f"  Filter: category='antibiotic'  ({elapsed:.1f} ms)")
        for r in filtered:
            print(f"    id={r.id}  score={r.score:.4f}  title={r.payload.get('title')}  category={r.payload.get('category')}")

        section("6. Client-side RRF hybrid fusion (two dense queries)")
        semantic_q = "bacterial infection needs antibiotic"
        keyword_q = "amoxicillin penicillin"
        semantic_results = client.points.search(
            COLLECTION, vector=fake_embedding(semantic_q), limit=10, with_payload=True,
        )
        keyword_results = client.points.search(
            COLLECTION, vector=fake_embedding(keyword_q), limit=10, with_payload=True,
        )
        fused = reciprocal_rank_fusion(
            [semantic_results, keyword_results],
            limit=5,
            ranking_constant_k=60,
        )
        print(f"  Semantic query: '{semantic_q}'")
        print(f"  Keyword query:  '{keyword_q}'")
        print(f"  RRF fused top-{len(fused)}:")
        for r in fused:
            print(f"    id={r.id}  score={r.score:.4f}  title={r.payload.get('title')}")

        section("7. Delete collection")
        client.collections.delete(COLLECTION)
        print(f"  Deleted '{COLLECTION}'. Exists now? {client.collections.exists(COLLECTION)}")

    print("\nSmoke test complete.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
