"""Shared domain models used across preferences, filter, and later phases."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class BudgetBand(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class CandidateRestaurant(BaseModel):
    """Compact restaurant payload for filtering / LLM input (architecture §7.2)."""

    id: str
    name: str
    location: str | None = None
    city: str | None = None
    cuisines: list[str] = Field(default_factory=list)
    rating: float | None = None
    votes: int = 0
    cost_for_two: int | None = None
    budget_band: BudgetBand | None = None
    rest_types: list[str] = Field(default_factory=list)
    dishes_liked: list[str] = Field(default_factory=list)
    online_order: bool | None = None
    book_table: bool | None = None
    listed_type: str | None = None
    url: str | None = None

    def to_llm_dict(self) -> dict[str, Any]:
        """LLM-facing dict without bulky/extra display fields."""
        return {
            "id": self.id,
            "name": self.name,
            "location": self.location,
            "cuisines": self.cuisines,
            "rating": self.rating,
            "votes": self.votes,
            "cost_for_two": self.cost_for_two,
            "budget_band": self.budget_band.value if self.budget_band else None,
            "rest_types": self.rest_types,
            "dishes_liked": self.dishes_liked,
            "online_order": self.online_order,
            "book_table": self.book_table,
        }


class FilterResult(BaseModel):
    """Structured filter output, including empty-match hints."""

    preferences: dict[str, Any]
    candidates: list[CandidateRestaurant] = Field(default_factory=list)
    total_matched: int = 0
    candidates_returned: int = 0
    empty: bool = False
    hints: list[str] = Field(default_factory=list)

    @property
    def llm_candidates(self) -> list[dict[str, Any]]:
        return [c.to_llm_dict() for c in self.candidates]


class RecommendationItem(BaseModel):
    """Single ranked recommendation for API/UI display."""

    rank: int
    id: str
    name: str
    cuisine: str
    rating: float | None = None
    estimated_cost: int | None = None
    location: str | None = None
    explanation: str
    url: str | None = None


class RecommendationResponse(BaseModel):
    """End-to-end recommend output (architecture §9.1)."""

    query: dict[str, Any]
    summary: str | None = None
    results: list[RecommendationItem] = Field(default_factory=list)
    hints: list[str] = Field(default_factory=list)
    meta: dict[str, Any] = Field(default_factory=dict)
