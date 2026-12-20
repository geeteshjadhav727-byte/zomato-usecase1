"""Unit tests for Phase 1 cleaning helpers."""

from src.ingestion.clean import (
    budget_band,
    parse_cost,
    parse_rating,
    parse_votes,
    parse_yes_no,
    split_list_field,
    stable_restaurant_id,
)


def test_parse_rating_variants():
    assert parse_rating("4.1/5") == 4.1
    assert parse_rating("4.1 /5") == 4.1
    assert parse_rating("NEW") is None
    assert parse_rating("-") is None
    assert parse_rating("") is None
    assert parse_rating(None) is None


def test_parse_cost_commas_and_boundaries():
    assert parse_cost("1,200") == 1200
    assert parse_cost("800") == 800
    assert parse_cost(None) is None
    assert budget_band(400) == "low"
    assert budget_band(401) == "medium"
    assert budget_band(800) == "medium"
    assert budget_band(801) == "high"
    assert budget_band(None) is None


def test_split_and_votes_and_yes_no():
    assert split_list_field("North Indian, Chinese, ") == [
        "North Indian",
        "Chinese",
    ]
    assert parse_votes("2,556") == 2556
    assert parse_yes_no("Yes") is True
    assert parse_yes_no("No") is False
    assert parse_yes_no("") is None


def test_stable_id_deterministic():
    a = stable_restaurant_id("Onesta", "2469, Banashankari")
    b = stable_restaurant_id("Onesta", "2469, Banashankari")
    c = stable_restaurant_id("Onesta", "Somewhere else")
    assert a == b
    assert a != c
    assert a.startswith("r_")
