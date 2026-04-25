# LocalRx — DoraHacks Submission Write-Up

> Paste this into the DoraHacks submission form. Under 500 words.

---

## What We Built

**LocalRx** is an offline-first medical reference engine for healthcare workers in low-connectivity clinics. Type symptoms in natural language, get ranked differential diagnoses with treatment protocols, filtered by locally available medicines. No internet. No cloud. No patient data exposure. Sub-15ms search.

This is **not a chatbot**. It's a deterministic search engine where every result is traceable to verified WHO data. LLMs hallucinate — clinicians need source-attributed answers when a child's life is at stake at 2am with no internet.

## Which Technical Requirements We Used

**Hybrid Fusion (Primary):** Every search query runs dual-signal retrieval fused via Reciprocal Rank Fusion (RRF). The semantic signal embeds the user's natural language query via `all-MiniLM-L6-v2` and finds conditions by meaning ("feels like burning in chest" → GERD). The keyword signal matches exact drug names, ICD codes, and specific terms ("paracetamol" matches paracetamol, not just "pain reliever"). RRF merges both ranked lists in a single VectorAI DB API call — no external BM25 index, no Python glue code.

**Filtered Search (Secondary):** Every search supports structured metadata filters — category, specialty, age group, route, risk level, drug class — all executed inside VectorAI DB, not as post-processing in Python. When a clinician toggles "pediatric only," the filter runs during the search, not after. That's the difference between 15ms and 200ms.

**Bonus — 100% Offline:** All embeddings generated locally (sentence-transformers, 80MB model, CPU-only). VectorAI DB runs in Docker. Zero network calls in the query path. The entire application runs on a single machine — including a $200 ARM tablet in a rural clinic.

## Why VectorAI DB

VectorAI DB is the **entire brain** of LocalRx, not a sidecar. Every query is a VectorAI DB call. We chose it over alternatives for three reasons:

1. **Native hybrid fusion.** Pinecone and ChromaDB don't have built-in RRF. We'd have to maintain a separate BM25 index and fuse results in Python. VectorAI does it in one call.

2. **Filtered search inside the engine.** With FAISS or raw HNSW, we'd do a vector search, pull 1000 results, then filter in Python. VectorAI applies metadata filters during search. That's real-time for a clinician.

3. **Runs in Docker offline.** Pinecone is cloud-only. Medical data on a patient's device should never touch a cloud server. VectorAI runs locally — that's not a bonus feature, it's the core product requirement for healthcare in low-resource settings.

## Why This Matters

WHO estimates 50% of the global population lacks access to essential health services. In rural clinics across Sub-Saharan Africa, South Asia, and Southeast Asia, internet connectivity is intermittent at best. Existing medical reference tools (UpToDate, DynaMed) require subscriptions and constant internet. LocalRx requires neither.

## Tech Stack

Actian VectorAI DB (Docker) · FastAPI (Python) · sentence-transformers/all-MiniLM-L6-v2 · HTML/CSS/JS · 70 medical records from WHO open data sources.

## Data Sources

WHO ICD-11 (open) · WHO Essential Medicines List 2023 (open) · WHO Clinical Guidelines (open).
