"""User preference schema and validation (Phase 2)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from src.common.config import get_settings
from src.common.models import BudgetBand


class UserPreferences(BaseModel):
    """
    Hard-filter inputs plus soft text for later LLM ranking.

    ``additional_preferences`` is intentionally ignored by the filter layer.
    """

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    location: str = Field(..., min_length=1, description="Locality or city name")
    budget: BudgetBand
    cuisine: str | None = Field(default=None, description="Optional cuisine preference")
    min_rating: float | None = Field(
        default=None,
        description="Minimum rating 0–5; omitted means no rating filter",
    )
    additional_preferences: str | None = Field(
        default=None,
        description="Free text soft preferences for LLM only",
    )
    top_k: int | None = Field(
        default=None,
        description="Final recommendations to return later (clamped 1–10)",
    )

    @field_validator("location")
    @classmethod
    def location_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("location must not be empty")
        return cleaned

    @field_validator("cuisine")
    @classmethod
    def normalize_cuisine(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("additional_preferences")
    @classmethod
    def normalize_additional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        # Soft cap for prompt safety (edge P2-09)
        return cleaned[:2000]

    @field_validator("min_rating", mode="before")
    @classmethod
    def coerce_min_rating(cls, value: Any) -> Any:
        if value is None or value == "":
            return None
        return value

    @field_validator("min_rating")
    @classmethod
    def clamp_min_rating(cls, value: float | None) -> float | None:
        if value is None:
            return None
        return max(0.0, min(5.0, float(value)))

    @field_validator("top_k", mode="before")
    @classmethod
    def coerce_top_k(cls, value: Any) -> Any:
        if value is None or value == "":
            return None
        return value

    @field_validator("top_k")
    @classmethod
    def clamp_top_k(cls, value: int | None) -> int | None:
        if value is None:
            return None
        return max(1, min(10, int(value)))

    @model_validator(mode="after")
    def apply_default_top_k(self) -> UserPreferences:
        if self.top_k is None:
            self.top_k = get_settings().default_top_k
        return self

    def to_public_dict(self) -> dict[str, Any]:
        data = self.model_dump(mode="json")
        return data
