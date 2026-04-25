"""
LocalRx — Hybrid search backed by Actian VectorAI DB.

Every query runs two signals and fuses them with Reciprocal Rank Fusion:
  1. Semantic — VectorAI DB cosine similarity on the embedded query.
  2. Keyword — client-side BM25-style token-overlap scoring over the
     (filtered) collection via the SDK's scroll API.

Metadata filters are applied INSIDE VectorAI DB for both signals.
"""

from __future__ import annotations

import re
from typing import Any, Optional

from actian_vectorai import (
    Field,
    FilterBuilder,
    ScoredPoint,
    VectorAIClient,
    reciprocal_rank_fusion,
)
from sentence_transformers import SentenceTransformer

TOKEN_RE = re.compile(r"[a-z0-9]+")

STOPWORDS = frozenset({
    "a", "an", "the", "and", "or", "of", "in", "on", "for", "to", "with",
    "is", "are", "was", "were", "be", "been", "can", "could", "should",
    "would", "how", "what", "why", "when", "where", "my", "me", "i", "you",
    "it", "this", "that", "from", "as", "at", "by", "has", "have", "had",
    "do", "does", "did", "but", "not", "no", "about", "need", "use",
})

SEARCHABLE_FIELDS = ("title", "summary", "content_body", "keywords")


def _tokens(text: str) -> list[str]:
    return [t for t in TOKEN_RE.findall(text.lower()) if t not in STOPWORDS and len(t) >= 2]


def build_filter(filters: dict[str, Any]) -> Optional[Any]:
    clean = {k: v for k, v in filters.items() if v not in (None, "", [])}
    if not clean:
        return None
    builder = FilterBuilder()
    for key, value in clean.items():
        builder = builder.must(Field(key).eq(value))
    return builder.build()


def _haystack_tokens(payload: dict[str, Any]) -> set[str]:
    blob = " ".join(str(payload.get(f, "")) for f in SEARCHABLE_FIELDS)
    return set(TOKEN_RE.findall(blob.lower()))


def compute_matched_keywords(query: str, payload: dict[str, Any]) -> list[str]:
    q_tokens = set(_tokens(query))
    if not q_tokens:
        return []
    return sorted(q_tokens & _haystack_tokens(payload))


def keyword_retrieval(
    client: VectorAIClient,
    collection: str,
    query: str,
    filter_obj: Optional[Any],
    limit: int,
) -> list[ScoredPoint]:
    """BM25-style keyword scoring over the collection.

    Scrolls all (filtered) records and computes token-overlap against the
    query. With ~30 records per collection this takes <5ms.
    """
    q_tokens = set(_tokens(query))
    if not q_tokens:
        return []

    all_points, _ = client.points.scroll(
        collection,
        filter=filter_obj,
        limit=500,
        with_payload=True,
    )

    scored: list[ScoredPoint] = []
    for point in all_points:
        payload = point.payload or {}
        h_tokens = _haystack_tokens(payload)
        matched = q_tokens & h_tokens
        if not matched:
            continue
        score = len(matched) / len(q_tokens)
        scored.append(ScoredPoint(id=point.id, score=score, payload=payload))

    scored.sort(key=lambda sp: sp.score, reverse=True)
    return scored[:limit]


def hybrid_search(
    client: VectorAIClient,
    model: SentenceTransformer,
    collection: str,
    query: str,
    filters: dict[str, Any],
    top_k: int,
) -> list[dict[str, Any]]:
    """Two-signal hybrid search fused with SDK-native RRF.

    Signal 1 (semantic): embed the full query → VectorAI DB cosine search.
    Signal 2 (keyword):  scroll candidates → compute token overlap client-side.
    Fusion: actian_vectorai.reciprocal_rank_fusion() merges the two ranked lists.
    """
    query_vec = model.encode(
        query,
        normalize_embeddings=True,
        show_progress_bar=False,
    ).tolist()

    filter_obj = build_filter(filters)
    fetch_limit = max(top_k * 3, 20)

    semantic_results: list[ScoredPoint] = client.points.search(
        collection,
        vector=query_vec,
        limit=fetch_limit,
        filter=filter_obj,
        with_payload=True,
    )

    keyword_results: list[ScoredPoint] = keyword_retrieval(
        client, collection, query, filter_obj, limit=fetch_limit,
    )

    semantic_scores = {p.id: p.score for p in semantic_results}
    keyword_scores = {p.id: p.score for p in keyword_results}

    fused = reciprocal_rank_fusion(
        [semantic_results, keyword_results],
        limit=top_k,
        ranking_constant_k=60,
    )

    max_rrf = fused[0].score if fused else 0.0

    results: list[dict[str, Any]] = []
    for point in fused:
        payload = point.payload or {}
        rrf_norm = (point.score / max_rrf) if max_rrf > 0 else 0.0
        results.append({
            "id": str(point.id),
            "rrf_score": rrf_norm,
            "semantic_score": max(semantic_scores.get(point.id, 0.0), 0.0),
            "keyword_score": max(keyword_scores.get(point.id, 0.0), 0.0),
            "metadata": payload,
            "matched_keywords": compute_matched_keywords(query, payload),
        })

    return results
