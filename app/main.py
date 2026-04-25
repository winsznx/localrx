"""
LocalRx — FastAPI application.

Thin orchestration layer: receives queries, embeds them, delegates to
Actian VectorAI DB for hybrid-fused search, returns results.
Auto-ingests CSV data on first startup if collections are empty.
"""

from __future__ import annotations

import asyncio
import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path

from actian_vectorai import VectorAIClient
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sentence_transformers import SentenceTransformer

from app.config import settings
from app.ingest import collections_populated, ingest_all
from app.models import (
    FilterValuesResponse,
    HealthResponse,
    ResultItem,
    SearchRequest,
    SearchResponse,
    StatsResponse,
)
from app.search import hybrid_search

log = logging.getLogger("localrx")

COLLECTIONS: dict[str, str] = {
    "drugs":        settings.vectorai_collection_drugs,
    "guidelines":   settings.vectorai_collection_guidelines,
    "conditions":   settings.vectorai_collection_conditions,
    "interactions": settings.vectorai_collection_interactions,
}


class ServiceState:
    client: VectorAIClient | None = None
    model: SentenceTransformer | None = None


state = ServiceState()


async def _connect_with_retry(server: str, retries: int = 30) -> VectorAIClient:
    for attempt in range(1, retries + 1):
        try:
            client = VectorAIClient(server)
            client.__enter__()
            info = client.health_check()
            log.info("Connected to %s (attempt %d)", info.get("version"), attempt)
            return client
        except Exception:
            if attempt == retries:
                raise
            log.info("VectorAI DB not ready (attempt %d/%d), retrying...", attempt, retries)
            await asyncio.sleep(2)
    raise RuntimeError("unreachable")


@asynccontextmanager
async def lifespan(app: FastAPI):
    server = f"{settings.vectorai_host}:{settings.vectorai_port}"
    log.info("Connecting to VectorAI DB at %s", server)
    client = await _connect_with_retry(server)
    state.client = client

    log.info("Loading embedding model: %s", settings.embedding_model)
    state.model = SentenceTransformer(settings.embedding_model)

    if not collections_populated(client):
        log.info("Collections empty — running auto-ingest...")
        total = ingest_all(client, state.model, verbose=False)
        log.info("Auto-ingested %d records", total)
    else:
        counts = {label: client.points.count(name) for label, name in COLLECTIONS.items()}
        log.info("Collections already populated: %s", counts)

    try:
        yield
    finally:
        state.client = None
        client.__exit__(None, None, None)


app = FastAPI(
    title="LocalRx",
    description="Offline medical reference engine powered by Actian VectorAI DB",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _resolve(label: str) -> str:
    if label not in COLLECTIONS:
        raise HTTPException(status_code=400, detail=f"Unknown collection '{label}'. Valid: {list(COLLECTIONS)}")
    return COLLECTIONS[label]


def _require() -> tuple[VectorAIClient, SentenceTransformer]:
    if state.client is None or state.model is None:
        raise HTTPException(status_code=503, detail="Service starting — try again in a few seconds")
    return state.client, state.model


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    collections: dict[str, int] = {l: 0 for l in COLLECTIONS}
    db_status, status = "not_connected", "degraded"
    if state.client:
        try:
            info = state.client.health_check()
            db_status = info.get("version", "connected")
            for label, name in COLLECTIONS.items():
                if state.client.collections.exists(name):
                    collections[label] = state.client.points.count(name)
            status = "ok"
        except Exception as e:
            db_status = f"error: {type(e).__name__}"
    return HealthResponse(
        status=status,
        vectorai_db=db_status,
        embedding_model=settings.embedding_model,
        collections=collections,
    )


@app.post("/search", response_model=SearchResponse)
async def search(req: SearchRequest) -> SearchResponse:
    client, model = _require()
    name = _resolve(req.collection)

    t0 = time.perf_counter()
    raw = hybrid_search(
        client=client, model=model, collection=name,
        query=req.query,
        filters=req.filters.model_dump(exclude_none=True),
        top_k=req.top_k,
    )
    ms = (time.perf_counter() - t0) * 1000

    results = [
        ResultItem(
            id=r["id"],
            title=r["metadata"].get("title", ""),
            summary=r["metadata"].get("summary", ""),
            content_body=r["metadata"].get("content_body", ""),
            score=min(max(r["rrf_score"], 0.0), 1.0),
            semantic_score=min(max(r["semantic_score"], 0.0), 1.0),
            keyword_score=min(max(r["keyword_score"], 0.0), 1.0),
            category=r["metadata"].get("category", ""),
            specialty=r["metadata"].get("specialty", ""),
            risk_level=r["metadata"].get("risk_level", ""),
            matched_keywords=r["matched_keywords"],
            source=r["metadata"].get("source", ""),
        )
        for r in raw
    ]
    return SearchResponse(results=results, query_time_ms=round(ms, 2), total_results=len(results))


@app.get("/filters", response_model=FilterValuesResponse)
async def filters() -> FilterValuesResponse:
    return FilterValuesResponse(
        categories=["antibiotic", "analgesic", "antimalarial", "antihypertensive", "antidiabetic",
                     "bronchodilator", "corticosteroid", "opioid", "uterotonic", "antitubercular",
                     "anticonvulsant", "antidepressant", "rehydration", "micronutrient", "supplement",
                     "infectious", "chronic", "emergency", "nutritional", "hematologic", "interaction"],
        specialties=["general", "infectious disease", "pediatrics", "cardiology", "endocrinology",
                      "respiratory", "obstetrics", "emergency medicine", "neonatology", "hematology",
                      "palliative care", "psychiatry", "radiology", "critical care"],
        age_groups=["neonate", "child", "adult", "all"],
        routes=["oral", "injection", "inhaled", "sublingual", "n/a"],
        risk_levels=["low", "moderate", "high"],
        drug_classes=["penicillin", "NSAID", "artemisinin combination", "biguanide",
                      "beta-2 agonist", "ACE inhibitor", "calcium channel blocker",
                      "thiazide diuretic", "opioid agonist", "aminoglycoside",
                      "fluoroquinolone", "tetracycline", "cephalosporin", "SSRI",
                      "benzodiazepine", "glucocorticoid", "rifamycin", "hydrazide",
                      "sulfonamide combination", "electrolyte", "mineral supplement",
                      "fat-soluble vitamin", "iron preparation", "prostaglandin",
                      "posterior pituitary hormone", "insulin", "non-opioid analgesic"],
    )


@app.get("/stats", response_model=StatsResponse)
async def stats() -> StatsResponse:
    collections = {l: 0 for l in COLLECTIONS}
    total = 0
    if state.client:
        try:
            for label, name in COLLECTIONS.items():
                if state.client.collections.exists(name):
                    c = state.client.points.count(name)
                    collections[label] = c
                    total += c
        except Exception:
            pass
    return StatsResponse(
        total_records=total, collections=collections,
        embedding_model=settings.embedding_model, embedding_dim=settings.embedding_dim,
    )


@app.get("/record/{record_id}")
async def get_record(record_id: str, collection: str = "drugs") -> dict:
    client, _ = _require()
    name = _resolve(collection)
    try:
        points = client.points.get(name, ids=[record_id])
    except Exception:
        try:
            points = client.points.get(name, ids=[int(record_id)])
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Lookup failed: {e}")
    if not points:
        raise HTTPException(status_code=404, detail=f"Record '{record_id}' not found")
    p = points[0]
    return {"id": str(p.id), **(p.payload or {})}


FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
if FRONTEND_DIR.is_dir():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
