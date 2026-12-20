"""Deterministic restaurant filtering before any LLM call (Phase 2)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import pandas as pd

from src.common.config import get_settings
from src.common.models import BudgetBand, CandidateRestaurant, FilterResult
from src.ingestion.build_store import load_store
from src.preferences.schema import UserPreferences

logger = logging.getLogger(__name__)

CANDIDATE_COLUMNS = [
    "id",
    "name",
    "location",
    "city",
    "cuisines",
    "rating",
    "votes",
    "cost_for_two",
    "budget_band",
    "rest_types",
    "dishes_liked",
    "online_order",
    "book_table",
    "listed_type",
    "url",
]


def _as_list(value: Any) -> list[Any]:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return []
    if isinstance(value, list):
        return value
    # numpy / pyarrow list-like
    try:
        return list(value)
    except TypeError:
        return []


def _contains_ci(haystack: str | None, needle: str) -> bool:
    if not haystack:
        return False
    return needle.casefold() in str(haystack).casefold()


def _cuisine_matches(cuisines: Any, cuisine: str) -> bool:
    needle = cuisine.casefold()
    for item in _as_list(cuisines):
        token = str(item).casefold()
        if needle == token or needle in token:
            return True
    return False


def empty_match_hints(preferences: UserPreferences) -> list[str]:
    """User-facing suggestions when hard filters yield nothing."""
    hints = [
        "No restaurants matched your filters.",
        "Check location spelling — try a known locality from the dataset "
        "(this data is largely Bangalore-centric).",
    ]
    if preferences.cuisine:
        hints.append("Try removing or broadening the cuisine filter.")
    if preferences.min_rating is not None and preferences.min_rating > 0:
        hints.append("Try lowering the minimum rating.")
    hints.append("Try a different budget band (low / medium / high).")
    return hints


class RestaurantFilter:
    """Apply hard filters and return a capped candidate shortlist."""

    def __init__(
        self,
        store: pd.DataFrame | None = None,
        *,
        data_path: Path | None = None,
        candidate_limit: int | None = None,
    ) -> None:
        settings = get_settings()
        self.candidate_limit = candidate_limit or settings.candidate_limit
        if store is not None:
            self._df = store.copy()
        else:
            self._df = load_store(data_path or settings.data_path)

    @property
    def frame(self) -> pd.DataFrame:
        return self._df

    def filter(self, preferences: UserPreferences | dict[str, Any]) -> FilterResult:
        prefs = (
            preferences
            if isinstance(preferences, UserPreferences)
            else UserPreferences.model_validate(preferences)
        )

        matched = self._apply_hard_filters(prefs)
        total = len(matched)

        if total == 0:
            logger.info(
                "No matches for location=%r budget=%s cuisine=%r min_rating=%s",
                prefs.location,
                prefs.budget.value,
                prefs.cuisine,
                prefs.min_rating,
            )
            return FilterResult(
                preferences=prefs.to_public_dict(),
                candidates=[],
                total_matched=0,
                candidates_returned=0,
                empty=True,
                hints=empty_match_hints(prefs),
            )

        ranked = self._sort(matched)
        limited = ranked.head(self.candidate_limit)
        candidates = [self._to_candidate(row) for row in limited.to_dict(orient="records")]

        logger.info(
            "Filtered candidates: matched=%s returned=%s limit=%s",
            total,
            len(candidates),
            self.candidate_limit,
        )

        return FilterResult(
            preferences=prefs.to_public_dict(),
            candidates=candidates,
            total_matched=total,
            candidates_returned=len(candidates),
            empty=False,
            hints=[],
        )

    def _apply_hard_filters(self, prefs: UserPreferences) -> pd.DataFrame:
        df = self._df

        # 1. Location — case-insensitive contains on location OR city
        loc = prefs.location
        location_mask = df["location"].map(lambda v: _contains_ci(v if pd.notna(v) else None, loc))
        city_mask = df["city"].map(lambda v: _contains_ci(v if pd.notna(v) else None, loc))
        df = df.loc[location_mask | city_mask]

        # 2. Budget band — exact match; null bands excluded
        df = df.loc[df["budget_band"].astype("string").str.casefold() == prefs.budget.value]

        # 3. Cuisine (optional) — token/substring match on cuisine list
        if prefs.cuisine:
            cuisine = prefs.cuisine
            df = df.loc[df["cuisines"].map(lambda c: _cuisine_matches(c, cuisine))]

        # 4. Minimum rating — exclude null ratings from ≥ filter
        if prefs.min_rating is not None:
            df = df.loc[df["rating"].notna() & (df["rating"] >= prefs.min_rating)]

        return df

    @staticmethod
    def _sort(df: pd.DataFrame) -> pd.DataFrame:
        work = df.copy()
        work["_rating_sort"] = work["rating"].fillna(-1.0)
        work["_name_sort"] = work["name"].fillna("").astype(str).str.casefold()
        work = work.sort_values(
            by=["_rating_sort", "votes", "_name_sort", "id"],
            ascending=[False, False, True, True],
            kind="mergesort",
        )
        return work.drop(columns=["_rating_sort", "_name_sort"])

    @staticmethod
    def _to_candidate(row: dict[str, Any]) -> CandidateRestaurant:
        band = row.get("budget_band")
        budget: BudgetBand | None
        if band is None or (isinstance(band, float) and pd.isna(band)):
            budget = None
        else:
            budget = BudgetBand(str(band).casefold())

        payload = {key: row.get(key) for key in CANDIDATE_COLUMNS}
        payload["cuisines"] = [str(x) for x in _as_list(payload.get("cuisines"))]
        payload["rest_types"] = [str(x) for x in _as_list(payload.get("rest_types"))]
        payload["dishes_liked"] = [str(x) for x in _as_list(payload.get("dishes_liked"))]
        payload["budget_band"] = budget
        payload["votes"] = int(payload.get("votes") or 0)

        cost = payload.get("cost_for_two")
        if cost is not None and not (isinstance(cost, float) and pd.isna(cost)):
            payload["cost_for_two"] = int(cost)
        else:
            payload["cost_for_two"] = None

        rating = payload.get("rating")
        if rating is not None and not (isinstance(rating, float) and pd.isna(rating)):
            payload["rating"] = float(rating)
        else:
            payload["rating"] = None

        for optional in ("location", "city", "listed_type", "url"):
            value = payload.get(optional)
            if value is not None and isinstance(value, float) and pd.isna(value):
                payload[optional] = None

        for flag in ("online_order", "book_table"):
            value = payload.get(flag)
            if value is not None and isinstance(value, float) and pd.isna(value):
                payload[flag] = None
            elif value is not None:
                payload[flag] = bool(value)

        return CandidateRestaurant.model_validate(payload)


def filter_restaurants(
    preferences: UserPreferences | dict[str, Any],
    *,
    store: pd.DataFrame | None = None,
    candidate_limit: int | None = None,
) -> FilterResult:
    """Convenience wrapper around ``RestaurantFilter``."""
    return RestaurantFilter(store=store, candidate_limit=candidate_limit).filter(
        preferences
    )
