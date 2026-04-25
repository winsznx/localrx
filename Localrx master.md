# LocalRx — Master Source of Truth

> **Offline-first medical reference engine for low-connectivity clinics.**
> Built for the Actian VectorAI DB Build Challenge · April 13–18, 2026

---

## 1. Vision (30-Second Pitch)

A healthcare worker in a rural clinic with no internet opens LocalRx on their tablet. They type "child 5 years fever rash joint pain" and in under 15ms get ranked differential diagnoses with treatment protocols, filtered by their local formulary. No cloud. No subscriptions. No patient data leaving the device. VectorAI DB is the entire brain — not a sidecar.

---

## 2. Why This Wins

| Judging Criteria (Weight) | How LocalRx Scores | Target |
|---|---|---|
| **VectorAI DB centrality (30%)** | DB IS the product. Every query = hybrid fusion + filtered vector search. Can articulate *why* VectorAI over Pinecone (needs cloud), pgvector (no native hybrid fusion), Chroma (no built-in RRF/DBSF). | 9/10 |
| **Real-world impact (25%)** | WHO estimates 50% of the global population lacks access to essential health services. Offline medical references save lives. | 10/10 |
| **Technical execution (25%)** | Clean architecture, typed Python, Docker Compose one-command setup, proper error handling, test coverage on core search logic. | 8/10 |
| **Demo & presentation (20%)** | Emotional narrative + polished UI + live search demo + clear architecture walkthrough. | 9/10 |
| **Bonus (judges' discretion)** | 100% offline, zero cloud dependency, runs on ARM (Docker ARM images), local embeddings only. | MAX |

**Differentiation strategy:** 80+ of 92 hackers will build RAG chatbots. LocalRx is NOT a chatbot. It's a search-first reference tool with no LLM dependency in the query path — pure vector search, fast, deterministic, explainable.

---

## 3. Technical Requirements Satisfied

### 3a. Hybrid Fusion (PRIMARY)
Every search query runs dual-signal retrieval fused via **Reciprocal Rank Fusion (RRF)**:
- **Semantic signal:** User's natural language symptom description → embedded via `all-MiniLM-L6-v2` → cosine similarity against condition description vectors
- **Keyword signal:** Exact drug names, ICD-11 codes, specific symptom terms → BM25-style keyword match
- **Fusion:** RRF merges both ranked lists into a single result set. This handles the critical medical case where "paracetamol" must match exactly (not just "pain reliever") while "feels like burning in chest" matches semantically to "GERD/acid reflux"

**Why RRF over DBSF:** RRF is rank-based (not score-based), making it robust when semantic and keyword scores are on different scales — which they always are in medical search. We can articulate this tradeoff to judges.

### 3b. Filtered Search (SECONDARY)
Every search supports structured metadata filters:
- `category`: e.g., "infectious", "chronic", "emergency", "pediatric"
- `severity`: "mild", "moderate", "severe", "critical"
- `age_group`: "neonate", "infant", "child", "adolescent", "adult", "elderly"
- `formulary_available`: boolean — filter to only show treatments available in user's local stock
- `region`: "tropical", "temperate", "universal"

Filters execute *inside* VectorAI DB, not as post-processing in Python. This is a key architectural talking point.

### 3c. Bonus: Offline / Local / ARM
- All embeddings generated locally via `sentence-transformers` (no OpenAI API calls)
- VectorAI DB runs in Docker (ARM-compatible images)
- Zero network calls in the query path
- Full app runs on a $200 ARM tablet

---

## 4. Architecture

```
┌───────────────────────────────────────────────────┐
│                   LocalRx App                     │
│                                                   │
│  ┌──────────┐     ┌──────────────┐    ┌─────────┐ │
│  │  Web UI   │───▶│  FastAPI     │───▶│VectorAI │ │
│  │(Next.js / │◀───│  Backend     │◀───│  DB     │ │
│  │ Tailwind) │    │  (Python)    │    │(Docker) │ │
│  └──────────┘     └──────┬───────┘    └─────────┘ │
│                         │                         │
│                  ┌──────┴───────┐                 │
│                  │ Embedding    │                 │
│                  │ Service      │                 │
│                  │(MiniLM-L6-v2)│                 │
│                  │  LOCAL only  │                 │
│                  └──────────────┘                 │
└───────────────────────────────────────────────────┘
         ▲ Everything inside this box
         │ runs on ONE machine. No internet.
```

### Component Responsibilities

| Component | Tech | Role |
|---|---|---|
| **VectorAI DB** | Docker container | Stores all medical records as vectors + metadata. Handles hybrid fusion search + filtered queries. THE core engine. |
| **FastAPI Backend** | Python 3.11+ | Thin orchestration layer. Receives search query → embeds it → calls VectorAI DB → returns results. ~200 LOC. |
| **Embedding Service** | `sentence-transformers/all-MiniLM-L6-v2` | Loaded once at startup. Converts query text → 384-dim vector. Runs on CPU, ~50ms per query. No GPU needed. |
| **Web UI** | HTML + Tailwind CSS + vanilla JS (or Next.js if time) | Search bar, results list, filter sidebar, condition detail cards. Polished, medical-themed, responsive. |

---

## 5. Data Model

### 5a. Collection: `conditions`
Each record represents one medical condition/diagnosis.

```json
{
  "id": "cond_001",
  "name": "Malaria (P. falciparum)",
  "icd_code": "B50.9",
  "description": "Acute febrile illness caused by Plasmodium falciparum parasite transmitted via Anopheles mosquito bites. Presents with cyclical fever, chills, sweating, headache, myalgia. Can progress to severe malaria with cerebral involvement, severe anemia, respiratory distress, or multi-organ failure.",
  "symptoms_text": "fever chills sweating headache muscle pain fatigue nausea vomiting diarrhea jaundice anemia splenomegaly",
  "treatment_protocol": "First-line: Artemisinin-based combination therapy (ACT) — Artemether-Lumefantrine for uncomplicated cases. Severe: IV Artesunate. Supportive: antipyretics, fluids, blood transfusion if Hb < 5g/dL.",
  "drugs": ["artemether", "lumefantrine", "artesunate", "paracetamol"],
  "category": "infectious",
  "severity": "moderate",
  "age_group": ["child", "adult", "elderly"],
  "region": "tropical",
  "formulary_available": true,
  "source": "WHO Essential Medicines List 2023 / WHO Guidelines for Malaria 2022"
}
```

**Vector fields (named vectors):**
- `description_vector`: 384-dim embedding of `description` field (semantic search target)
- `symptoms_vector`: 384-dim embedding of `symptoms_text` field (symptom matching)

### 5b. Collection: `drugs`
Each record represents one drug/medication.

```json
{
  "id": "drug_001",
  "name": "Artemether-Lumefantrine",
  "generic_names": ["artemether", "lumefantrine"],
  "brand_names": ["Coartem", "Riamet"],
  "description": "Fixed-dose artemisinin-based combination therapy for uncomplicated P. falciparum malaria. First-line treatment recommended by WHO.",
  "indications": "Uncomplicated Plasmodium falciparum malaria",
  "contraindications": "First trimester pregnancy, severe hepatic impairment, known hypersensitivity, concurrent use of CYP3A4 inhibitors",
  "dosage_text": "Adults: 4 tablets at 0, 8, 24, 36, 48, 60 hours. Children 5-15kg: 1 tablet per dose. Take with fatty food for absorption.",
  "side_effects": "headache, dizziness, anorexia, abdominal pain, QT prolongation (rare)",
  "interactions": ["metoclopramide", "ketoconazole", "erythromycin", "grapefruit"],
  "category": "antimalarial",
  "who_essential": true,
  "formulary_available": true,
  "source": "WHO Model List of Essential Medicines 2023"
}
```

**Vector fields:**
- `description_vector`: 384-dim embedding of `description`

### 5c. Target Dataset Size
- **~120 conditions** covering WHO priority diseases + common presentations
- **~80 drugs** from WHO Essential Medicines List
- Total records: ~200. Small enough to index in seconds, large enough to demonstrate real search quality.

### 5d. Data Sources (all open/public domain)
- WHO International Classification of Diseases (ICD-11) — free, open
- WHO Model List of Essential Medicines (23rd edition, 2023) — free, open
- WHO clinical guidelines (malaria, TB, HIV, maternal health) — free, open
- British National Formulary (BNF) open summaries
- OpenWHO clinical briefs

---

## 6. Search Flow (Happy Path)

```
User types: "child 5 years fever rash joint pain"
User sets filters: age_group=child, severity=any, region=tropical

    │
    ▼
[FastAPI receives query + filters]
    │
    ▼
[Embedding service encodes query → 384-dim vector]
    │
    ▼
[VectorAI DB hybrid search call]
  ├─ Semantic: cosine similarity on description_vector
  ├─ Keyword: BM25 match on symptoms_text + name + drugs[]
  ├─ Fusion: RRF(semantic_rank, keyword_rank, k=60)
  ├─ Filters: age_group CONTAINS "child", region IN ["tropical","universal"]
  └─ Top K: 10
    │
    ▼
[Results returned: ranked list of conditions]
  1. Dengue Fever (score: 0.92)
  2. Measles (score: 0.87)
  3. Chikungunya (score: 0.84)
  4. Rubella (score: 0.79)
  5. Juvenile Idiopathic Arthritis (score: 0.71)
    │
    ▼
[UI renders result cards with:]
  - Condition name + ICD code
  - Matched symptoms highlighted
  - Severity badge
  - Treatment protocol (expandable)
  - Drug list with formulary availability indicator
  - "Why this result" — shows semantic score + keyword matches
```

### Failure States

| Failure | Handling |
|---|---|
| Empty query | UI validation — "Please describe symptoms" |
| No results above threshold | Show "No strong matches found. Try broader symptoms." + suggest removing filters |
| VectorAI DB container down | Health check on startup, clear error: "Database not running. Run `docker compose up`" |
| Embedding model fails to load | Startup check with retry (3x), fallback error page |
| Malformed filters | FastAPI Pydantic validation → 422 with clear message |

---

## 7. Tech Stack (Locked)

| Layer | Choice | Rationale |
|---|---|---|
| Vector DB | Actian VectorAI DB (Docker) | The whole point. Hybrid fusion + filtered search native. |
| Backend | FastAPI (Python 3.11) | Async, typed, auto-docs, fast. Thin layer. |
| Embeddings | `sentence-transformers/all-MiniLM-L6-v2` | 384-dim, 80MB, fast on CPU, no GPU needed, MIT license. |
| Frontend | HTML + Tailwind CSS + Alpine.js | No build step. Instant. Polished. Ships as static files. |
| Containerization | Docker Compose | One `docker compose up` starts everything. |
| Data format | JSON seed files | `conditions.json`, `drugs.json` → ingested on first run. |

**Explicitly NOT using:**
- No LLM in the query path (no OpenAI, no Anthropic API calls for search)
- No Streamlit (every other hackathon submission will use it)
- No CLIP/image models (reliability risk in 3 days)
- No external APIs of any kind at runtime

---

## 8. API Design

### `POST /search`
```json
// Request
{
  "query": "child 5 years fever rash joint pain",
  "filters": {
    "age_group": "child",
    "severity": null,
    "region": "tropical",
    "formulary_available": true
  },
  "top_k": 10
}

// Response
{
  "results": [
    {
      "id": "cond_042",
      "name": "Dengue Fever",
      "icd_code": "A90",
      "score": 0.92,
      "semantic_score": 0.89,
      "keyword_score": 0.95,
      "description": "...",
      "treatment_protocol": "...",
      "drugs": ["paracetamol", "oral rehydration salts"],
      "severity": "moderate",
      "matched_keywords": ["fever", "rash", "joint pain"],
      "formulary_available": true
    }
  ],
  "query_time_ms": 12,
  "total_results": 5
}
```

### `POST /drug-lookup`
```json
// Request
{
  "query": "paracetamol dosage children",
  "filters": {
    "who_essential": true,
    "formulary_available": true
  },
  "top_k": 5
}
```

### `GET /health`
```json
{
  "status": "ok",
  "vectorai_db": "connected",
  "embedding_model": "loaded",
  "conditions_count": 120,
  "drugs_count": 80
}
```

### `GET /stats`
Returns collection statistics for the demo walkthrough.

---

## 9. UI Design

**Aesthetic direction:** Clinical-clean with warmth. Think "modern hospital kiosk meets mobile-first search." White/light gray background, deep teal (#0D7377) as primary accent, coral (#E85D4A) for severity/alert badges, generous spacing, clear typography.

**Font choices:** `DM Sans` (headings — clean, medical-friendly) + `Source Sans 3` (body — highly readable at small sizes).

### Layout

```
┌─────────────────────────────────────────────┐
│  🏥 LocalRx              [Offline ●]        │
├─────────────────────────────────────────────┤
│                                             │
│  ┌─────────────────────────────────────┐    │
│  │ 🔍 Describe symptoms...             │    │
│  └─────────────────────────────────────┘    │
│                                             │
│  Filters: [Age ▼] [Severity ▼] [Region ▼]  │
│           [☑ Formulary only]                │
│                                             │
├─────────────────────────────────────────────┤
│                                             │
│  ┌─ Result Card ──────────────────────┐     │
│  │ 1. Dengue Fever          A90       │     │
│  │ ██████████░░ 92% match             │     │
│  │ 🟡 Moderate  🌍 Tropical           │     │
│  │                                    │     │
│  │ Matched: fever, rash, joint pain   │     │
│  │                                    │     │
│  │ [▶ Treatment Protocol]             │     │
│  │ [▶ Drug Details]                   │     │
│  │ [▶ Why This Result]                │     │
│  └────────────────────────────────────┘     │
│                                             │
│  ┌─ Result Card ──────────────────────┐     │
│  │ 2. Measles                B05.9    │     │
│  │ ██████████░░ 87% match             │     │
│  │ ...                                │     │
│  └────────────────────────────────────┘     │
│                                             │
├─────────────────────────────────────────────┤
│  ⚕ Reference tool only. Not diagnostic.    │
│  Data: WHO Essential Medicines 2023         │
└─────────────────────────────────────────────┘
```

### Key UI Features
- **"Why This Result" expander:** Shows semantic score vs keyword score breakdown. Demonstrates hybrid fusion visually to judges.
- **Formulary toggle:** Real-time filter — shows VectorAI filtered search in action.
- **Query time badge:** Shows "<15ms" prominently. Proves VectorAI performance claim.
- **Offline indicator:** Green dot always on. Reinforces zero-cloud narrative.
- **Medical disclaimer footer:** "Reference tool only. Not a substitute for clinical judgment." Essential for credibility.

---

## 10. Build Plan (3 Days)

### Day 1 — Foundation (Wednesday April 16)
| Block | Task | Output |
|---|---|---|
| Morning | Set up repo, Docker Compose (VectorAI DB + FastAPI), verify VectorAI connection | Running containers, health endpoint |
| Afternoon | Build data ingestion script: load `conditions.json` + `drugs.json`, embed with MiniLM, upsert to VectorAI DB | 200 records indexed, verified via API |
| Evening | Implement `/search` endpoint with hybrid fusion + filters, test with curl | Working search returning ranked results |

**Day 1 exit criteria:** `curl POST /search` with "fever headache child" returns ranked conditions with scores.

### Day 2 — UI + Polish (Thursday April 17)
| Block | Task | Output |
|---|---|---|
| Morning | Build frontend: search bar, filter controls, result cards | Static HTML + Tailwind + Alpine.js connected to API |
| Afternoon | Add drug lookup, "Why This Result" panel, formulary toggle, severity badges | Full feature set working |
| Evening | Polish: animations, loading states, error handling, mobile responsive | Production-quality UI |

**Day 2 exit criteria:** Full app works end-to-end in browser. Looks professional, not hacky.

### Day 3 — Demo + Submit (Friday April 18)
| Block | Task | Output |
|---|---|---|
| Morning | Write README (architecture diagram, setup instructions, screenshots), add LICENSE | Submission-ready repo |
| Afternoon | Record demo video (Loom, 3-5 min): narrative + live search + architecture explanation | Compelling demo video |
| Evening | Final testing, push to GitHub, submit on DoraHacks before 18:00 UTC | SUBMITTED |

**Day 3 exit criteria:** DoraHacks submission complete with GitHub link, demo video, and write-up.

---

## 11. File Structure

```
localrx/
├── docker-compose.yml          # VectorAI DB + FastAPI services
├── Dockerfile                  # FastAPI app container
├── README.md                   # Submission README (see §13)
├── LICENSE                     # MIT
├── requirements.txt            # Python deps
│
├── backend/
│   ├── main.py                 # FastAPI app (~200 LOC)
│   ├── search.py               # Search logic: embed → hybrid query → format results
│   ├── ingest.py               # Data loading: JSON → embed → upsert to VectorAI
│   ├── models.py               # Pydantic request/response models
│   ├── config.py               # VectorAI connection, model config
│   └── embedding.py            # MiniLM wrapper: load model, encode text
│
├── data/
│   ├── conditions.json         # 120 medical conditions (WHO sources)
│   └── drugs.json              # 80 essential medicines (WHO EML)
│
├── frontend/
│   ├── index.html              # Single-page app
│   ├── styles.css              # Tailwind + custom medical theme
│   └── app.js                  # Alpine.js search logic
│
├── tests/
│   ├── test_search.py          # Core search quality tests
│   └── test_ingest.py          # Data loading tests
│
└── docs/
    ├── architecture.png        # System diagram for README
    └── demo-script.md          # Demo video script
```

**Total estimated LOC:** ~500 (backend) + ~300 (frontend) + ~200 (data/config) = ~1000 LOC

---

## 12. Demo Video Script (3–5 min)

### Opening (30s)
"Imagine you're a healthcare worker in a rural clinic. It's 2am, the internet has been down for hours, and a mother brings in a child with a high fever and a rash. You need answers now. This is LocalRx."

### Live Demo (2 min)
1. Show the app running — point out "Offline" indicator
2. Type: "child 5 years high fever rash joint pain" → show results appear in <15ms
3. Click "Why This Result" on Dengue → show hybrid fusion breakdown (semantic 0.89 + keyword 0.95 → RRF 0.92)
4. Toggle "Formulary only" filter → show results change in real-time
5. Change age filter to "adult" → show results re-rank
6. Search "paracetamol dosage children" in drug lookup → show drug details

### Architecture (1.5 min)
1. Show `docker-compose.yml` — "One command starts everything"
2. Show the search flow: query → embed locally → VectorAI hybrid search → results
3. Explain WHY VectorAI DB: "Native hybrid fusion means I don't glue BM25 + cosine myself. Filtered search runs inside the DB, not as Python post-processing. Zero cloud means this runs on a $200 tablet in a clinic with no internet."
4. Show query time: "Sub-15ms. That's real-time for a clinician."

### Close (30s)
"LocalRx isn't a chatbot. It's a search engine that treats VectorAI DB as the brain, not a sidecar. Every query is a hybrid fusion search with structured filters — the two features VectorAI DB was built for. Thank you."

---

## 13. README Template (for GitHub submission)

```markdown
# 🏥 LocalRx — Offline Medical Reference Engine

> Hybrid-search powered medical reference for healthcare workers in low-connectivity environments.
> Built with Actian VectorAI DB for the VectorAI DB Build Challenge 2026.

## The Problem
50% of the global population lacks access to essential health services (WHO).
In rural clinics, internet is unreliable. Cloud-based medical references fail when needed most.

## The Solution
LocalRx is a local-first medical reference engine that runs entirely offline.
Search symptoms in natural language, get ranked diagnoses with treatment protocols,
filtered by your clinic's available medicines.

**No internet. No cloud. No patient data exposure. Sub-15ms search.**

## Technical Requirements Used
- ✅ **Hybrid Fusion (RRF):** Semantic symptom matching + exact drug/ICD keyword matching
- ✅ **Filtered Search:** Age group, severity, region, formulary availability
- ✅ **Bonus:** 100% offline, zero cloud dependency, ARM-compatible Docker

## Quick Start
docker compose up
# App available at http://localhost:3000
# VectorAI DB dashboard at http://localhost:8080

## Architecture
[diagram]

## Tech Stack
- Actian VectorAI DB (Docker)
- FastAPI (Python 3.11)
- sentence-transformers/all-MiniLM-L6-v2 (local embeddings)
- HTML + Tailwind CSS + Alpine.js

## Data Sources
- WHO ICD-11 (open)
- WHO Essential Medicines List 2023 (open)
- WHO Clinical Guidelines (open)

## Demo Video
[Loom link]

## Disclaimer
LocalRx is a reference tool for healthcare education and quick lookup.
It is NOT a diagnostic system and does not replace clinical judgment.
```

---

## 14. Risk Register

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| VectorAI DB Python SDK has undocumented quirks | HIGH | HIGH | Join Discord immediately, read all examples, test SDK on Day 1 morning before building anything else |
| Hybrid fusion API not matching docs | MEDIUM | HIGH | Fall back to manual RRF: run semantic + keyword as separate queries, fuse in Python. Document the workaround. |
| MiniLM model too slow on CPU | LOW | MEDIUM | Model is 80MB, inference is ~50ms. Pre-tested. If slow, reduce `max_seq_length` to 128. |
| Medical data accuracy concerns | MEDIUM | LOW | Use only WHO-published data. Add disclaimer. Frame as "reference tool" not "diagnostic system." |
| Demo video quality | MEDIUM | HIGH | Write script (§12) BEFORE recording. Do 2 takes minimum. Use Loom for clean recording. |
| Time overrun on UI | MEDIUM | MEDIUM | UI is Day 2. If behind schedule, ship functional-but-plain HTML. Search quality > UI polish. |

---

## 15. Submission Checklist

- [ ] Public GitHub repo with clean README
- [ ] `docker compose up` starts entire app (one command)
- [ ] Working demo video (3–5 min, Loom or YouTube unlisted)
- [ ] Write-up: what you built, why, which technical requirement
- [ ] DoraHacks submission before **April 18, 2026 18:00 UTC**
- [ ] Repo contains: source code, data files, Dockerfile, docker-compose.yml
- [ ] README has: architecture diagram, setup instructions, tech stack, data sources
- [ ] App shows: hybrid fusion scores, filter controls, query time, offline indicator
- [ ] Medical disclaimer present in UI and README
- [ ] Tested on clean machine (clone → docker compose up → works)

---

## 16. Key Talking Points for Judges

If judges ask "why VectorAI DB?", have these ready:

1. **"Hybrid fusion is native."** Pinecone and Chroma don't have built-in RRF/DBSF. I'd have to maintain a separate BM25 index and glue the results in Python. VectorAI does it in one API call.

2. **"Filtered search runs inside the DB."** With FAISS or raw HNSW, I'd do a vector search, get 1000 results, then filter in Python. VectorAI applies metadata filters during the search, not after. That's the difference between 15ms and 200ms.

3. **"Zero cloud is the whole point."** Medical data on a patient's device should never touch a cloud server. Pinecone is cloud-only. Weaviate Cloud is cloud-only. VectorAI runs in a Docker container on a $200 ARM tablet. That's not a bonus feature — it's the core product requirement for healthcare in low-resource settings.

4. **"No LLM in the loop."** This is a search engine, not a chatbot. LLMs hallucinate. When a clinician searches for drug interactions, they need deterministic, source-attributed results. VectorAI's hybrid search gives ranked, explainable results from verified WHO data.

---

## 17. Post-Hackathon Expansion (mention in demo if time)

- Expand to 2000+ conditions (full ICD-11)
- Multi-language support (French, Swahili, Hindi — re-embed with multilingual MiniLM)
- Offline sync: when internet available, pull updated WHO guidelines
- Drug interaction cross-reference (query drug → find contraindicated conditions)
- Community formulary sharing (export/import formulary configs between clinics)

This shows judges you're thinking beyond the hackathon — that this could be a real product.

---

*This document is the single source of truth. All implementation decisions defer to this spec. If a decision isn't covered here, flag it before coding.*