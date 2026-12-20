"""LLM ranking + merge, with heuristic fallback orchestration."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from src.common.config import get_settings
from src.common.models import (
    CandidateRestaurant,
    FilterResult,
    RecommendationItem,
    RecommendationResponse,
)
from src.filter.restaurant_filter import RestaurantFilter
from src.preferences.schema import UserPreferences
from src.prompt.builder import build_messages
from src.recommender.fallback import heuristic_rank, heuristic_summary
from src.recommender.llm_client import (
    LLMClient,
    LLMConfigError,
    LLMError,
    create_llm_client,
)

logger = logging.getLogger(__name__)

_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL | re.IGNORECASE)


def extract_json_object(text: str) -> dict[str, Any]:
    """Parse model output as JSON; strip markdown fences if present."""
    raw = text.strip()
    fence = _FENCE_RE.search(raw)
    if fence:
        raw = fence.group(1).strip()

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        # Best-effort: first {...} block
        start = raw.find("{")
        end = raw.rfind("}")
        if start < 0 or end <= start:
            raise
        data = json.loads(raw[start : end + 1])

    if not isinstance(data, dict):
        raise ValueError("LLM JSON root must be an object")
    return data


def parse_llm_recommendations(
    text: str,
    *,
    known_ids: set[str],
    top_k: int,
) -> tuple[str | None, list[dict[str, Any]]]:
    """
    Validate LLM JSON. Drop unknown IDs and duplicates.

    Returns (summary, recommendations). Raises ValueError if nothing usable.
    """
    data = extract_json_object(text)
    summary = data.get("summary")
    if summary is not None:
        summary = str(summary).strip() or None

    recs = data.get("recommendations")
    if not isinstance(recs, list):
        raise ValueError("Missing recommendations list")

    cleaned: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in recs:
        if not isinstance(item, dict):
            continue
        rid = str(item.get("id", "")).strip()
        if not rid or rid not in known_ids or rid in seen:
            continue
        seen.add(rid)
        explanation = str(item.get("explanation") or "").strip()
        if not explanation:
            explanation = "Selected as a strong match for your preferences."
        cleaned.append(
            {
                "id": rid,
                "rank": len(cleaned) + 1,
                "explanation": explanation,
            }
        )
        if len(cleaned) >= top_k:
            break

    if not cleaned:
        raise ValueError("No valid candidate IDs in LLM output")
    return summary, cleaned


def merge_recommendations(
    ranked: list[dict[str, Any]],
    candidates: list[CandidateRestaurant],
) -> list[RecommendationItem]:
    by_id = {c.id: c for c in candidates}
    items: list[RecommendationItem] = []
    for entry in ranked:
        cand = by_id.get(entry["id"])
        if cand is None:
            continue
        items.append(
            RecommendationItem(
                rank=int(entry["rank"]),
                id=cand.id,
                name=cand.name,
                cuisine=", ".join(cand.cuisines) if cand.cuisines else "",
                rating=cand.rating,
                estimated_cost=cand.cost_for_two,
                location=cand.location,
                explanation=str(entry["explanation"]),
                url=cand.url,
            )
        )
    # Normalize ranks 1..n
    for idx, item in enumerate(items, start=1):
        item.rank = idx
    return items


def _backfill(
    ranked: list[dict[str, Any]],
    candidates: list[CandidateRestaurant],
    preferences: UserPreferences,
    top_k: int,
) -> list[dict[str, Any]]:
    """If LLM returned fewer than top_k, append heuristic picks."""
    if len(ranked) >= top_k:
        return ranked[:top_k]
    have = {r["id"] for r in ranked}
    remaining = [c for c in candidates if c.id not in have]
    extras = heuristic_rank(remaining, preferences, top_k=top_k - len(ranked))
    merged = list(ranked)
    for extra in extras:
        extra["rank"] = len(merged) + 1
        merged.append(extra)
    return merged


class RecommendationEngine:
    """filter → prompt → LLM → validate → present (or fallback)."""

    def __init__(
        self,
        *,
        restaurant_filter: RestaurantFilter | None = None,
        llm_client: LLMClient | None = None,
        use_llm: bool = True,
    ) -> None:
        self.filter = restaurant_filter or RestaurantFilter()
        self._llm_client = llm_client
        self.use_llm = use_llm

    def _get_llm(self) -> LLMClient:
        if self._llm_client is not None:
            return self._llm_client
        return create_llm_client()

    def recommend(
        self, preferences: UserPreferences | dict[str, Any]
    ) -> RecommendationResponse:
        prefs = (
            preferences
            if isinstance(preferences, UserPreferences)
            else UserPreferences.model_validate(preferences)
        )
        top_k = prefs.top_k or get_settings().default_top_k

        filtered: FilterResult = self.filter.filter(prefs)
        if filtered.empty:
            return RecommendationResponse(
                query=prefs.to_public_dict(),
                summary=None,
                results=[],
                hints=filtered.hints,
                meta={
                    "candidates_considered": 0,
                    "llm_used": False,
                    "fallback": False,
                    "empty": True,
                },
            )

        candidates = filtered.candidates
        known_ids = {c.id for c in candidates}

        # Explicit heuristic mode (CLI --no-llm / use_llm=False)
        if not self.use_llm:
            ranked = heuristic_rank(candidates, prefs, top_k=top_k)
            results = merge_recommendations(ranked, candidates)
            return RecommendationResponse(
                query=prefs.to_public_dict(),
                summary=heuristic_summary(prefs, len(ranked)),
                results=results,
                hints=[],
                meta={
                    "candidates_considered": filtered.candidates_returned,
                    "total_matched": filtered.total_matched,
                    "llm_used": False,
                    "fallback": True,
                    "fallback_reason": "LLM disabled",
                    "empty": False,
                },
            )

        # Fail loudly on missing credentials (no silent fallback)
        settings = get_settings()
        if self._llm_client is None and not settings.has_llm_credentials:
            raise LLMConfigError(
                "LLM_API_KEY is not set. Paste your Groq key into .env "
                "(LLM_API_KEY=...), or pass use_llm=False / --no-llm for "
                "heuristic ranking."
            )

        try:
            client = self._get_llm()
            messages = build_messages(prefs, candidates, top_k=top_k)
            raw = client.complete(messages)
            summary, ranked = parse_llm_recommendations(
                raw, known_ids=known_ids, top_k=top_k
            )
            ranked = _backfill(ranked, candidates, prefs, top_k)
        except (LLMConfigError, LLMError):
            raise
        except (ValueError, json.JSONDecodeError) as exc:
            raise LLMError(f"LLM returned unusable output: {exc}") from exc

        results = merge_recommendations(ranked, candidates)
        return RecommendationResponse(
            query=prefs.to_public_dict(),
            summary=summary,
            results=results,
            hints=[],
            meta={
                "candidates_considered": filtered.candidates_returned,
                "total_matched": filtered.total_matched,
                "llm_used": True,
                "fallback": False,
                "fallback_reason": None,
                "empty": False,
            },
        )


def recommend(
    preferences: UserPreferences | dict[str, Any],
    *,
    restaurant_filter: RestaurantFilter | None = None,
    llm_client: LLMClient | None = None,
    use_llm: bool = True,
) -> RecommendationResponse:
    """Public orchestration entrypoint."""
    engine = RecommendationEngine(
        restaurant_filter=restaurant_filter,
        llm_client=llm_client,
        use_llm=use_llm,
    )
    return engine.recommend(preferences)
