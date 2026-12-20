"""Heuristic ranking when the LLM is unavailable or returns bad output."""

from __future__ import annotations

import math
from typing import Any

from src.common.models import CandidateRestaurant
from src.preferences.schema import UserPreferences


def _cuisine_overlap_bonus(candidate: CandidateRestaurant, cuisine: str | None) -> float:
    if not cuisine:
        return 0.0
    needle = cuisine.casefold()
    score = 0.0
    for token in candidate.cuisines:
        t = token.casefold()
        if needle == t:
            score += 15.0
        elif needle in t or t in needle:
            score += 8.0
    return score


def _budget_bonus(candidate: CandidateRestaurant, preferences: UserPreferences) -> float:
    if candidate.budget_band and candidate.budget_band == preferences.budget:
        return 5.0
    return 0.0


def score_candidate(
    candidate: CandidateRestaurant, preferences: UserPreferences
) -> float:
    rating = candidate.rating or 0.0
    votes = max(0, candidate.votes or 0)
    return (
        rating * 20.0
        + math.log1p(votes) * 2.0
        + _cuisine_overlap_bonus(candidate, preferences.cuisine)
        + _budget_bonus(candidate, preferences)
    )


def heuristic_rank(
    candidates: list[CandidateRestaurant],
    preferences: UserPreferences,
    *,
    top_k: int | None = None,
) -> list[dict[str, Any]]:
    """
    Return ranked recommendation dicts: id, rank, explanation.

    Shape matches the LLM JSON recommendations list.
    """
    k = top_k or preferences.top_k or 5
    ordered = sorted(
        candidates,
        key=lambda c: (
            -score_candidate(c, preferences),
            -(c.rating if c.rating is not None else -1.0),
            -c.votes,
            c.name.casefold(),
            c.id,
        ),
    )[:k]

    results: list[dict[str, Any]] = []
    for idx, cand in enumerate(ordered, start=1):
        cuisine_note = (
            f" Matches cuisine '{preferences.cuisine}'."
            if preferences.cuisine
            and any(
                preferences.cuisine.casefold() in t.casefold() for t in cand.cuisines
            )
            else ""
        )
        rating_note = (
            f" Rating {cand.rating}/5."
            if cand.rating is not None
            else " Rating unavailable."
        )
        explanation = (
            f"Matched your filters; ranked by rating and popularity.{rating_note}"
            f"{cuisine_note}"
        )
        results.append(
            {
                "id": cand.id,
                "rank": idx,
                "explanation": explanation.strip(),
            }
        )
    return results


def heuristic_summary(
    preferences: UserPreferences, count: int
) -> str:
    cuisine = preferences.cuisine or "any cuisine"
    return (
        f"Showing {count} option(s) in {preferences.location} for a "
        f"{preferences.budget.value} budget ({cuisine}), ranked without the LLM."
    )
