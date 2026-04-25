# Actian VectorAI DB — SDK Reference

**Date:** 2026-04-16
**SDK version:** 0.1.0b2 (beta)
**Server version:** Actian VectorAI DB 1.0.0 / VDE 1.0.0
**Source:** [github.com/hackmamba-io/actian-vectorAI-db-beta](https://github.com/hackmamba-io/actian-vectorAI-db-beta)

## Docker

**Image:** `williamimoh/actian-vectorai-db:latest` (multi-arch: amd64 + arm64)

**Pull:**
```bash
docker pull williamimoh/actian-vectorai-db:latest
```

**Run with compose:**
```yaml
services:
  vectoraidb:
    image: williamimoh/actian-vectorai-db:latest
    container_name: vectoraidb
    ports:
      - "50051:50051"
    volumes:
      - ./data:/data
    restart: unless-stopped
    stop_grace_period: 2m
```

- **Port:** `50051` — gRPC (NOT 8080 as originally guessed)
- **Volume:** `/data` inside container holds persisted collections + `vde.log`
- **Logs:** `docker logs vectoraidb` OR `./data/vde.log` on host

## Python SDK

**Package name:** `actian-vectorai` (dash, not underscore). Module: `actian_vectorai`.

**Two install methods** (both work):

```bash
# Option 1: local wheel from the cloned repo
pip install /Users/mac/actian-vectorAI-db-beta/actian_vectorai-0.1.0b2-py3-none-any.whl

# Option 2: PyPI
pip install actian-vectorai
```

**Python:** 3.10 or higher required.

**Dependencies (pulled automatically):**
- `grpcio >= 1.70.0`
- `protobuf >= 5.29.2`
- `pydantic >= 2.10.0`
- `numpy >= 1.26.0`

## Core API

### Client classes

```python
from actian_vectorai import VectorAIClient, AsyncVectorAIClient

with VectorAIClient("localhost:50051") as client:
    info = client.health_check()     # {"title": ..., "version": ...}
    ...
```

### Namespaces

| Namespace | Purpose |
|---|---|
| `client.collections` | Create, list, get_info, delete, update, exists, recreate, get_or_create |
| `client.points` | CRUD, upsert, search, query, count, scroll, payload ops, field indexes |
| `client.vde` | Engine lifecycle: open, close, flush, snapshots, rebuild, compact |

### Collection creation

```python
from actian_vectorai import VectorParams, Distance, HnswConfigDiff

client.collections.create(
    "drugs",
    vectors_config=VectorParams(size=384, distance=Distance.Cosine),
    hnsw_config=HnswConfigDiff(m=16, ef_construct=200),  # optional
)
```

### Point upsert

```python
from actian_vectorai import PointStruct

client.points.upsert("drugs", [
    PointStruct(
        id=1,                          # int or str (UUIDs work)
        vector=[0.1, 0.2, ...],        # 384-dim
        payload={                      # arbitrary JSON-like dict
            "title": "Amoxicillin",
            "category": "antibiotic",
        },
    ),
    ...
])

# Bulk upload with auto-batching
client.upload_points("drugs", points, batch_size=256)
```

### Vector search

```python
results = client.points.search(
    "drugs",
    vector=query_embedding,        # list[float]
    limit=10,
    with_payload=True,             # default True
    score_threshold=0.5,           # optional
)
for r in results:
    print(r.id, r.score, r.payload)
```

### Filter DSL (metadata filtering)

**Filtering runs INSIDE the DB during search — not post-processing.**

```python
from actian_vectorai import Field, FilterBuilder, has_id

# Equality
f = FilterBuilder().must(Field("category").eq("antibiotic")).build()

# Range
f = FilterBuilder().must(Field("price").between(100.0, 500.0)).build()
f = FilterBuilder().must(Field("year").gte(2023)).build()

# OR (any_of)
f = FilterBuilder().must(Field("category").any_of(["books", "toys"])).build()

# AND + NOT
f = (
    FilterBuilder()
    .must(Field("category").eq("antibiotic"))
    .must_not(Field("deprecated").eq(True))
    .build()
)

# Operator shorthand
cond = Field("category").eq("antibiotic") & Field("risk_level").eq("low")
f = cond.build()

# Use in search
results = client.points.search("drugs", vector=q, limit=10, filter=f)
```

Available field operators: `.eq()`, `.any_of()`, `.between()`, `.gte()`, `.lte()`, `.gt()`, `.lt()`, `.match()`.
Boolean combinators: `.must()`, `.must_not()`, `.should()`.
Helpers: `has_id([...])`, `is_empty()`, `is_null()`.

## Hybrid Fusion — IMPORTANT

**The SDK provides RRF and DBSF as CLIENT-SIDE helpers** — you run multiple searches, then fuse.

```python
from actian_vectorai import reciprocal_rank_fusion, distribution_based_score_fusion

# Run two searches — e.g., dense embedding + sparse/BM25 embedding
dense  = client.points.search("col", vector=dense_query,  limit=50)
sparse = client.points.search("col", vector=sparse_query, limit=50)

# RRF fusion
fused = reciprocal_rank_fusion(
    [dense, sparse],
    limit=10,
    ranking_constant_k=60,
    weights=[0.7, 0.3],        # optional per-list weighting
)

# DBSF fusion (normalize scores, then average)
fused = distribution_based_score_fusion([dense, sparse], limit=10)
```

**Server-side fusion also exists** via `client.points.query()`:

```python
from actian_vectorai import Fusion, PrefetchQuery

# Multi-stage prefetch + fusion — single API call
results = client.points.query(
    "drugs",
    prefetch=[
        PrefetchQuery(using="dense",  limit=50),
        PrefetchQuery(using="sparse", limit=50),
    ],
    query={"fusion": Fusion.RRF},
    limit=10,
)
```

### Dense + Sparse named vectors

```python
from actian_vectorai import SparseVector, SparseVectorParams

# Collection with both dense and sparse named vectors
client.collections.create(
    "hybrid_col",
    vectors_config={
        "dense": VectorParams(size=384, distance=Distance.Cosine),
    },
    sparse_vectors_config={
        "sparse": SparseVectorParams(),
    },
)

# Upsert with both vectors
points = [PointStruct(
    id=1,
    vector={
        "dense":  dense_embed(text),
        "sparse": SparseVector(indices=[10, 42, 99], values=[1.2, 0.8, 2.1]),
    },
    payload={"text": text},
)]

# Dense search
dense_results = client.points.search("hybrid_col", vector=q, vector_name="dense", limit=10)

# Sparse search
sparse_results = client.points.search(
    "hybrid_col",
    vector=sparse_q.values,
    vector_name="sparse",
    sparse_indices=sparse_q.indices,
    limit=10,
)
```

## Supported Distance Metrics

- `Distance.Cosine` — cosine similarity (default, recommended for normalized vectors)
- `Distance.Euclid` — L2 distance
- `Distance.Dot` — dot product

## Server Status & Known Limitations (v1.0.0)

From the SDK README:

- **44/67 SDK methods** are fully available on the live server. 23 are implemented client-side awaiting server support.
- `create_field_index` — server returns `UNIMPLEMENTED` (but filtered search still works without explicit indexes)
- **Sparse-vector writes** — server-limited in current build. Dense + sparse named collections may reject sparse upserts.
- Multi-dense-vector writes — server-limited
- `has_id` filters validated for both int and UUID IDs

### Known issues (from README)

- CRTX-202: Closing/deleting collections while I/O in progress is not supported
- CRTX-232: scroll API uses `cursor` to mean offset
- CRTX-233: `get_many` does not return vector IDs

## Implications for LocalRx

1. **We can delete our manual RRF from `app/search.py`** and use `actian_vectorai.reciprocal_rank_fusion()` directly. It implements the exact same formula.

2. **True hybrid (dense + sparse)**: we can create a named-vector collection, but sparse upserts may be server-limited. Pragmatic fallback: two dense queries — one of the raw query, one of just the keyword tokens — and fuse client-side.

3. **Filtered search is native inside the DB** — our `FilterOptions` model maps cleanly to `FilterBuilder` calls.

4. **Port must change** in `.env`: `VECTORAI_PORT=50051` (not 8080).

5. **gRPC transport** — the connection string is `"localhost:50051"`, no `http://` prefix.

6. **Python 3.10+** required — our current venv on Python 3.9 won't work for the SDK. Need a newer Python.
