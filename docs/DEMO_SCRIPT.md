# LocalRx — Demo Video Script (3–5 min)

> Teleprompter script. Record with Loom. Do 2 takes minimum.
> App must be running: `docker compose up` then open http://localhost:8000

---

## Opening (30s)

"Imagine you're a healthcare worker in a rural clinic. It's 2am, the internet has been down for hours, and a mother brings in a child with a high fever and a rash. You need answers now. This is LocalRx."

---

## Live Demo (2 min)

### 1. Show the app — point out the Offline indicator (green dot, always on)

### 2. Search: "warfarin NSAID bleeding" in Interactions tab
- Shows **Warfarin + NSAIDs** at rank #1 with clear score split:
  - semantic: 0.73 (meaning-based match)
  - keyword: 1.00 (exact token overlap — 3/3 terms hit)
  - RRF fused: 1.00
- Click to expand — show full interaction detail + matched keywords

> "This is hybrid fusion in action. The semantic signal understands MEANING — it knows warfarin and bleeding are related. The keyword signal catches EXACT terms — all three query words appear in this record. RRF merges both signals without needing to calibrate their scores."

### 3. Search: "malaria treatment pediatric" in Guidelines tab
- **Uncomplicated Malaria Treatment** at rank #1 (sem=0.68, kw=0.67)
- **Severe Malaria Management** at rank #2 (sem=0.62, kw=0.67)
- Note matched keywords: [malaria, treatment]

### 4. Switch to Drugs tab — search: "child fever rash"
- Paracetamol ranked #1 (matches "fever")
- Amoxicillin ranked #2 (matches "rash" in its description)
- Show filter: set Risk Level to "high" — results re-filter to only high-risk drugs

### 5. Show the query time — it's <40ms
> "Sub-40 milliseconds. That's real-time for a clinician. No spinner, no waiting."

### 6. Open Filters panel — toggle through Age Group, Specialty
- Show results change in real-time with each filter
> "Every filter runs INSIDE VectorAI DB, not as Python post-processing."

---

## Architecture (1.5 min)

### 1. Show terminal: `docker compose up`
> "One command. VectorAI DB starts, the backend auto-ingests 70 medical records, and the search UI is live."

### 2. Show the search flow
> "Query comes in. We embed it locally with MiniLM — no API call, no internet. Then two signals fire: a semantic vector search against VectorAI DB, and a keyword-overlap scoring pass over the filtered collection. The SDK's built-in reciprocal_rank_fusion merges both lists. Filters — category, age group, risk level — run inside the DB engine during search."

### 3. Explain WHY VectorAI DB
> "Why not Pinecone? Cloud-only — violates our offline requirement. Why not pgvector? No native hybrid fusion — we'd maintain a separate BM25 index. Why not FAISS? It's a library, not a database — no persistence, no metadata, no filters. VectorAI DB is the only vector database that gives us native fusion helpers AND runs in Docker offline."

### 4. Show query time again
> "Sub-40ms. 70 records indexed in 10 seconds at startup. This runs on a tablet."

---

## Close (30s)

"LocalRx isn't a chatbot. It's a search engine that treats VectorAI DB as the brain, not a sidecar. Every query is a hybrid fusion search with structured filters — the two features VectorAI DB was built for. 70 medical records from WHO open data. Zero cloud. Zero subscriptions. And it runs on a $200 ARM tablet in a clinic with no internet. Thank you."

---

## Recording Checklist

- [ ] Screen: 1920x1080, browser at 90% zoom
- [ ] Clean desktop, notifications off
- [ ] `docker compose up` running (verify http://localhost:8000/health shows all 70 records)
- [ ] Start with app already loaded
- [ ] Use these exact queries — they produce the best visual score differentiation:
  - "warfarin NSAID bleeding" → Interactions (sem=0.73 vs kw=1.00)
  - "malaria treatment pediatric" → Guidelines
  - "child fever rash" → Drugs
  - "pain severe" + filter risk=high → Drugs
- [ ] Speak slowly — judges may not be native English speakers
- [ ] Show query time after each search
- [ ] 2 takes minimum, pick the better one
