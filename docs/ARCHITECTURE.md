# LocalRx — Architecture

## System Overview

```
┌──────────────────────────────────────────────────────────┐
│                      LocalRx App                         │
│                                                          │
│  ┌────────────┐     ┌───────────────┐    ┌────────────┐  │
│  │  Frontend   │────▶│   FastAPI     │───▶│ VectorAI   │  │
│  │  (HTML/CSS/ │◀────│   Backend    │◀───│  DB        │  │
│  │   JS)       │     │  (Python)    │    │ (Docker)   │  │
│  └────────────┘     └──────┬────────┘    └────────────┘  │
│                            │                             │
│                     ┌──────┴────────┐                    │
│                     │  Embedding    │                    │
│                     │  Service      │                    │
│                     │ MiniLM-L6-v2  │                    │
│                     │  LOCAL only   │                    │
│                     └───────────────┘                    │
│                                                          │
│         Everything inside this box runs on               │
│         ONE machine. No internet required.               │
└──────────────────────────────────────────────────────────┘
```

## Component Responsibilities

| Component | Technology | Role |
|---|---|---|
| **Actian VectorAI DB** | Docker container | Stores all medical records as vectors + metadata. Handles hybrid fusion search (RRF) and filtered queries natively. THE core engine — not a sidecar. |
| **FastAPI Backend** | Python 3.11+ | Thin orchestration layer (~200 LOC). Receives search query, embeds it, calls VectorAI DB, formats results. |
| **Embedding Service** | `sentence-transformers/all-MiniLM-L6-v2` | Loaded once at startup. Converts query text to 384-dimensional vector. Runs on CPU, ~50ms/query. No GPU needed. |
| **Frontend** | HTML + CSS + vanilla JS | Search bar, filter controls, result cards with score breakdown, analytics panel. Served as static files by FastAPI. |

## Data Collections

| Collection | Records | Content | Vector Fields |
|---|---|---|---|
| `drugs` | 30 | WHO Essential Medicines with dosing, contraindications, interactions | 384-dim (title + summary + content_body + keywords) |
| `guidelines` | 15 | Clinical protocols (malaria, pneumonia, PPH, TB, HIV, etc.) | 384-dim |
| `conditions` | 15 | Disease descriptions with symptoms, diagnosis criteria, complications | 384-dim |
| `interactions` | 10 | Critical drug interaction pairs with mechanism and management | 384-dim |

**Total: 70 records.** Small enough to index in seconds, large enough to demonstrate real search quality across diverse medical domains.

## Search Flow — Happy Path

```
User types: "child 5 years fever rash joint pain"
User sets filters: age_group=child, region=tropical

    │
    ▼
[1. FastAPI receives POST /search with query + filters]
    │
    ▼
[2. Embedding service encodes query → 384-dim vector]
    │  Model: all-MiniLM-L6-v2 (local, ~50ms)
    │
    ▼
[3. VectorAI DB hybrid search — single API call]
    ├── Semantic: cosine similarity on embedding vectors
    ├── Keyword: BM25-style match on title, summary, keywords
    ├── Fusion: Reciprocal Rank Fusion (RRF) with k=60
    └── Filters: age_group="child" applied INSIDE the DB
    │
    ▼
[4. Results returned with dual scores]
    │  Each result carries: rrf_score, semantic_score, keyword_score
    │
    ▼
[5. Frontend renders ranked result cards]
    ├── Score bar: visual percentage
    ├── Category-coded left border (green/blue/purple/orange)
    ├── Expandable detail with score breakdown
    └── Query time displayed: "12ms"
```

## Failure States

| Failure | Detection | User Experience |
|---|---|---|
| Empty query | Frontend validation | "Describe symptoms or enter a drug name" |
| No results above threshold | Empty result set | "No matches found. Try broader terms or adjust filters." |
| VectorAI DB container down | `/health` endpoint check | Error banner: "Database not running. Run docker compose up" |
| Embedding model fails to load | Startup health check | App won't start — clear error in logs |
| Malformed filters | Pydantic validation | HTTP 422 with field-level error messages |
| Network timeout to DB | Connection error catch | Error banner with retry button |

## Reciprocal Rank Fusion (RRF)

RRF merges two independently ranked lists into a single fused ranking without requiring score calibration.

### Formula

For each document `d` appearing in ranked lists, the RRF score is:

```
RRF(d) = Σ  weight_i / (k + rank_i(d))
```

Where:
- `rank_i(d)` = 1-indexed position of document `d` in list `i`
- `k` = smoothing constant (default: 60)
- `weight_i` = per-signal weight (default: 1.0 for both)

### Why RRF over DBSF (Distribution-Based Score Fusion)

| Factor | RRF | DBSF |
|---|---|---|
| Score calibration needed | No — rank-based | Yes — score-based |
| Robustness to scale mismatch | High — ranks are always comparable | Low — semantic cosine [0,1] vs BM25 [0,∞] |
| Outlier sensitivity | Low — rank 1 vs rank 2 is the same gap as rank 50 vs rank 51 | High — one extreme score can dominate |
| Medical search suitability | Preferred — "paracetamol" must match exactly (keyword rank 1) while "chest burning" matches semantically (semantic rank 1). RRF fuses these naturally. | Risky — BM25 score for exact keyword match could be 10x higher than cosine similarity, distorting the fusion. |

### Example

```
Semantic results:        Keyword results:
  1. Dengue (0.95)         1. Malaria (0.90)
  2. Measles (0.87)        2. Dengue (0.75)
  3. Malaria (0.80)        3. Chikungunya (0.60)

RRF (k=60):
  Dengue:       1/(60+1) + 1/(60+2) = 0.01639 + 0.01613 = 0.03252  ← rank 1
  Malaria:      1/(60+3) + 1/(60+1) = 0.01587 + 0.01639 = 0.03226  ← rank 2
  Measles:      1/(60+2) + 0         = 0.01613                      ← rank 3
  Chikungunya:  0         + 1/(60+3) = 0.01587                      ← rank 4
```

Dengue ranks first because it appears in BOTH lists. Malaria is close behind. Items appearing in only one list are naturally penalized.

## Why Actian VectorAI DB

| Capability | VectorAI DB | Pinecone | pgvector | ChromaDB | FAISS |
|---|---|---|---|---|---|
| **Hybrid fusion (RRF/DBSF)** | Native, single API call | No native fusion | No native fusion | No native fusion | Vector only, no keyword |
| **Filtered search** | Inside the DB engine | Cloud-only filters | SQL WHERE (post-search) | Basic metadata filters | No filtering |
| **Runs offline** | Docker container | Cloud-only | Yes (with PostgreSQL) | Yes | Yes (library, no DB) |
| **Runs on ARM** | Docker ARM images | N/A (cloud) | Yes | Yes | Yes |
| **Single deployment** | `docker compose up` | SaaS account required | PostgreSQL + extension setup | Python process | Embedded in app code |
| **Why not for LocalRx** | **Selected** | Requires internet — violates offline requirement | No native hybrid fusion — must maintain separate BM25 index | No native RRF/DBSF — must implement fusion in Python | Not a database — no persistence, no metadata, no hybrid search |

### The One-Liner for Judges

> "VectorAI DB is the only vector database that gives us native hybrid fusion AND runs in a Docker container offline. For a medical reference tool in a clinic with no internet, that's not a nice-to-have — it's the only viable architecture."
