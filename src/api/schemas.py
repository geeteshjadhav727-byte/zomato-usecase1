"""API request/response schemas."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from src.common.models import BudgetBand, RecommendationItem
from src.preferences.schema import UserPreferences


class RecommendRequest(UserPreferences):
    """POST /recommend body — same as user preferences plus optional LLM toggle."""

    use_llm: bool = Field(
        default=True,
        description="If false, rank heuristically without calling Groq",
    )


class HealthResponse(BaseModel):
    status: str
    store_loaded: bool
    store_rows: int | None = None
    detail: str | None = None


class MetaListResponse(BaseModel):
    items: list[str]
    count: int


class RecommendApiResponse(BaseModel):
    query: dict[str, Any]
    summary: str | None = None
    results: list[RecommendationItem]
    hints: list[str] = Field(default_factory=list)
    meta: dict[str, Any] = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    detail: str


# Re-export for OpenAI docs clarity
BudgetBand = BudgetBand
