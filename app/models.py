"""
LocalRx — Pydantic models for API request/response contracts.
"""

from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class FilterOptions(BaseModel):
    category: Optional[str] = None
    specialty: Optional[str] = None
    age_group: Optional[str] = None
    route: Optional[str] = None
    formulary_tier: Optional[int] = None
    drug_class: Optional[str] = None
    risk_level: Optional[str] = None


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=500)
    filters: FilterOptions = Field(default_factory=FilterOptions)
    top_k: int = Field(default=10, ge=1, le=50)
    collection: str = Field(default="drugs")


class ResultItem(BaseModel):
    id: str
    title: str
    summary: str
    content_body: str
    score: float = Field(..., ge=0.0, le=1.0)
    semantic_score: float = Field(0.0, ge=0.0, le=1.0)
    keyword_score: float = Field(0.0, ge=0.0, le=1.0)
    category: str = ""
    specialty: str = ""
    risk_level: str = ""
    matched_keywords: List[str] = Field(default_factory=list)
    source: str = ""


class SearchResponse(BaseModel):
    results: List[ResultItem]
    query_time_ms: float
    total_results: int


class HealthResponse(BaseModel):
    status: str
    vectorai_db: str
    embedding_model: str
    collections: Dict[str, int] = Field(default_factory=dict)


class StatsResponse(BaseModel):
    total_records: int
    collections: Dict[str, int]
    embedding_model: str
    embedding_dim: int


class FilterValuesResponse(BaseModel):
    categories: List[str]
    specialties: List[str]
    age_groups: List[str]
    routes: List[str]
    risk_levels: List[str]
    drug_classes: List[str]
