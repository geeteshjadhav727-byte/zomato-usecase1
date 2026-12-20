"""Tests for preference validation."""

import pytest
from pydantic import ValidationError

from src.preferences.schema import UserPreferences


def test_valid_preferences_defaults_top_k():
    prefs = UserPreferences(location="Banashankari", budget="medium")
    assert prefs.location == "Banashankari"
    assert prefs.budget.value == "medium"
    assert prefs.top_k == 5
    assert prefs.cuisine is None


def test_rejects_missing_location_and_invalid_budget():
    with pytest.raises(ValidationError):
        UserPreferences(location="", budget="medium")
    with pytest.raises(ValidationError):
        UserPreferences(location="Banashankari", budget="cheap")


def test_clamps_rating_and_top_k():
    prefs = UserPreferences(
        location=" Indiranagar ",
        budget="high",
        min_rating=9,
        top_k=99,
        cuisine="  Italian  ",
        additional_preferences="  family-friendly  ",
    )
    assert prefs.location == "Indiranagar"
    assert prefs.min_rating == 5.0
    assert prefs.top_k == 10
    assert prefs.cuisine == "Italian"
    assert prefs.additional_preferences == "family-friendly"


def test_whitespace_cuisine_becomes_none():
    prefs = UserPreferences(location="JP Nagar", budget="low", cuisine="   ")
    assert prefs.cuisine is None
