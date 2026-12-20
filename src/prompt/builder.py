"""Build system/user prompts from preferences and filtered candidates."""

from __future__ import annotations

import json
from typing import Any

from src.common.models import CandidateRestaurant, FilterResult
from src.preferences.schema import UserPreferences
from src.prompt.templates import SYSTEM_PROMPT, USER_PROMPT_TEMPLATE


def _prefs_for_prompt(prefs: UserPreferences) -> dict[str, Any]:
    return {
        "location": prefs.location,
        "budget": prefs.budget.value,
        "cuisine": prefs.cuisine,
        "min_rating": prefs.min_rating,
        "top_k": prefs.top_k,
    }


def build_messages(
    preferences: UserPreferences,
    candidates: list[CandidateRestaurant] | FilterResult,
    *,
    top_k: int | None = None,
) -> list[dict[str, str]]:
    """Return OpenAI-style chat messages: system + user."""
    if isinstance(candidates, FilterResult):
        items = candidates.candidates
    else:
        items = candidates

    k = top_k or preferences.top_k or 5
    candidate_payload = [c.to_llm_dict() for c in items]
    additional = preferences.additional_preferences or "(none)"

    user_prompt = USER_PROMPT_TEMPLATE.format(
        preferences_json=json.dumps(_prefs_for_prompt(preferences), ensure_ascii=False, indent=2),
        additional_preferences=additional,
        candidates_json=json.dumps(candidate_payload, ensure_ascii=False, indent=2),
        top_k=k,
    )

    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]


def build_prompt_text(
    preferences: UserPreferences,
    candidates: list[CandidateRestaurant] | FilterResult,
    *,
    top_k: int | None = None,
) -> tuple[str, str]:
    """Return (system_prompt, user_prompt) for inspection/tests."""
    messages = build_messages(preferences, candidates, top_k=top_k)
    return messages[0]["content"], messages[1]["content"]
