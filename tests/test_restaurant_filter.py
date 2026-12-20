"""Tests for hard-filter logic (Phase 2)."""

from __future__ import annotations

import pandas as pd
import pytest

from src.common.config import get_settings
from src.filter.restaurant_filter import RestaurantFilter, filter_restaurants
from src.preferences.schema import UserPreferences


def _sample_store() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "id": "r_1",
                "name": "Onesta",
                "address": "A1",
                "location": "Banashankari",
                "city": "Banashankari",
                "cuisines": ["Pizza", "Cafe", "Italian"],
                "cost_for_two": 600,
                "budget_band": "medium",
                "rating": 4.6,
                "votes": 2556,
                "rest_types": ["Casual Dining", "Cafe"],
                "dishes_liked": ["Farmhouse Pizza"],
                "online_order": True,
                "book_table": True,
                "listed_type": "Cafes",
                "url": "https://example.com/onesta",
                "phone": "123",
            },
            {
                "id": "r_2",
                "name": "Cheap Bites",
                "address": "A2",
                "location": "Banashankari",
                "city": "Banashankari",
                "cuisines": ["South Indian"],
                "cost_for_two": 200,
                "budget_band": "low",
                "rating": 4.0,
                "votes": 100,
                "rest_types": ["Quick Bites"],
                "dishes_liked": [],
                "online_order": True,
                "book_table": False,
                "listed_type": "Delivery",
                "url": None,
                "phone": None,
            },
            {
                "id": "r_3",
                "name": "China Town",
                "address": "A3",
                "location": "Indiranagar",
                "city": "Indiranagar",
                "cuisines": ["Chinese", "Thai"],
                "cost_for_two": 700,
                "budget_band": "medium",
                "rating": 3.2,
                "votes": 50,
                "rest_types": ["Casual Dining"],
                "dishes_liked": ["Momos"],
                "online_order": False,
                "book_table": False,
                "listed_type": "Dine-out",
                "url": None,
                "phone": None,
            },
            {
                "id": "r_4",
                "name": "Null Rating Place",
                "address": "A4",
                "location": "Banashankari",
                "city": "Banashankari",
                "cuisines": ["Italian"],
                "cost_for_two": 500,
                "budget_band": "medium",
                "rating": None,
                "votes": 10,
                "rest_types": ["Cafe"],
                "dishes_liked": [],
                "online_order": None,
                "book_table": None,
                "listed_type": None,
                "url": None,
                "phone": None,
            },
            {
                "id": "r_5",
                "name": "Multi Chinese",
                "address": "A5",
                "location": "Banashankari",
                "city": "Banashankari",
                "cuisines": ["North Indian", "Chinese"],
                "cost_for_two": 550,
                "budget_band": "medium",
                "rating": 4.1,
                "votes": 200,
                "rest_types": ["Casual Dining"],
                "dishes_liked": [],
                "online_order": True,
                "book_table": False,
                "listed_type": "Dine-out",
                "url": None,
                "phone": None,
            },
        ]
    )


@pytest.fixture
def filt() -> RestaurantFilter:
    return RestaurantFilter(store=_sample_store(), candidate_limit=15)


def test_case_insensitive_location_and_budget(filt: RestaurantFilter):
    result = filt.filter(
        {"location": "banashankari", "budget": "medium", "top_k": 5}
    )
    ids = {c.id for c in result.candidates}
    assert "r_1" in ids
    assert "r_2" not in ids  # low budget
    assert "r_3" not in ids  # different location
    assert result.empty is False


def test_cuisine_matches_any_token(filt: RestaurantFilter):
    result = filt.filter(
        {
            "location": "Banashankari",
            "budget": "medium",
            "cuisine": "chinese",
        }
    )
    assert [c.id for c in result.candidates] == ["r_5"]


def test_min_rating_excludes_nulls(filt: RestaurantFilter):
    result = filt.filter(
        {
            "location": "Banashankari",
            "budget": "medium",
            "cuisine": "Italian",
            "min_rating": 4.0,
        }
    )
    ids = {c.id for c in result.candidates}
    assert ids == {"r_1"}
    assert "r_4" not in ids


def test_unknown_location_returns_hints(filt: RestaurantFilter):
    result = filt.filter({"location": "Delhi", "budget": "medium"})
    assert result.empty is True
    assert result.total_matched == 0
    assert result.candidates == []
    assert any("Bangalore" in h or "location" in h.lower() for h in result.hints)


def test_additional_preferences_do_not_hard_filter(filt: RestaurantFilter):
    with_soft = filt.filter(
        {
            "location": "Banashankari",
            "budget": "medium",
            "additional_preferences": "quick service only",
        }
    )
    without = filt.filter({"location": "Banashankari", "budget": "medium"})
    assert {c.id for c in with_soft.candidates} == {c.id for c in without.candidates}


def test_candidate_payload_shape_and_limit():
    big = _sample_store()
    # duplicate medium Banashankari rows to exceed limit
    extra = []
    for i in range(20):
        row = big.iloc[0].to_dict()
        row["id"] = f"r_extra_{i}"
        row["name"] = f"Place {i}"
        row["votes"] = i
        row["rating"] = 4.0 + (i % 5) * 0.1
        extra.append(row)
    store = pd.concat([big, pd.DataFrame(extra)], ignore_index=True)

    result = RestaurantFilter(store=store, candidate_limit=3).filter(
        {"location": "Banashankari", "budget": "medium"}
    )
    assert result.candidates_returned == 3
    assert result.total_matched >= 3

    llm = result.llm_candidates[0]
    assert set(llm.keys()) >= {
        "id",
        "name",
        "location",
        "cuisines",
        "rating",
        "votes",
        "cost_for_two",
        "budget_band",
        "rest_types",
        "dishes_liked",
        "online_order",
        "book_table",
    }
    assert "reviews_list" not in llm
    assert "phone" not in llm


def test_sort_is_deterministic(filt: RestaurantFilter):
    prefs = UserPreferences(location="Banashankari", budget="medium")
    a = [c.id for c in filt.filter(prefs).candidates]
    b = [c.id for c in filt.filter(prefs).candidates]
    assert a == b


@pytest.mark.integration
def test_real_store_banashankari_medium_italian():
    path = get_settings().data_path
    if not path.exists():
        pytest.skip("Processed store missing; run build_store first")

    result = filter_restaurants(
        {
            "location": "Banashankari",
            "budget": "medium",
            "cuisine": "Italian",
            "min_rating": 4.0,
        }
    )
    assert result.empty is False
    assert result.candidates_returned > 0
    assert all(
        any("italian" in c.casefold() for c in cand.cuisines)
        for cand in result.candidates
    )
    assert all(
        cand.rating is not None and cand.rating >= 4.0 for cand in result.candidates
    )
