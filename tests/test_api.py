"""Phase 4 API tests."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.api.store import reset_store_cache
from src.common.config import get_settings
from src.common.models import RecommendationItem, RecommendationResponse


@pytest.fixture(autouse=True)
def _reset_store():
    reset_store_cache()
    yield
    reset_store_cache()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def test_health_ok(client: TestClient):
    path = get_settings().data_path
    if not path.exists():
        pytest.skip("Processed store missing")
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["store_loaded"] is True
    assert body["store_rows"] > 0


def test_meta_locations_and_cuisines(client: TestClient):
    path = get_settings().data_path
    if not path.exists():
        pytest.skip("Processed store missing")

    loc = client.get("/meta/locations")
    assert loc.status_code == 200
    loc_body = loc.json()
    assert loc_body["count"] > 0
    assert "Banashankari" in loc_body["items"] or any(
        "banashankari" in x.casefold() for x in loc_body["items"]
    )

    cuisine = client.get("/meta/cuisines", params={"q": "ital"})
    assert cuisine.status_code == 200
    cuisine_body = cuisine.json()
    assert cuisine_body["count"] > 0
    assert any("italian" in x.casefold() for x in cuisine_body["items"])


def test_recommend_validation_error(client: TestClient):
    response = client.post("/recommend", json={"budget": "medium"})
    assert response.status_code == 422


def test_recommend_empty_results(client: TestClient):
    path = get_settings().data_path
    if not path.exists():
        pytest.skip("Processed store missing")

    response = client.post(
        "/recommend",
        json={
            "location": "DefinitelyNotARealPlaceXYZ",
            "budget": "medium",
            "use_llm": False,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["results"] == []
    assert body["hints"]
    assert body["meta"].get("empty") is True


def test_recommend_heuristic_happy_path(client: TestClient):
    path = get_settings().data_path
    if not path.exists():
        pytest.skip("Processed store missing")

    response = client.post(
        "/recommend",
        json={
            "location": "Banashankari",
            "budget": "medium",
            "cuisine": "Italian",
            "min_rating": 4.0,
            "top_k": 3,
            "use_llm": False,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert len(body["results"]) > 0
    first = body["results"][0]
    for key in ("rank", "name", "cuisine", "rating", "estimated_cost", "explanation"):
        assert key in first
    assert body["meta"]["llm_used"] is False
    assert body["meta"]["fallback"] is True


def test_recommend_llm_error_maps_to_502(client: TestClient, monkeypatch):
    path = get_settings().data_path
    if not path.exists():
        pytest.skip("Processed store missing")

    def _boom(*_args, **_kwargs):
        from src.recommender.llm_client import LLMError

        raise LLMError("simulated failure")

    monkeypatch.setattr("src.api.main.recommend", _boom)
    response = client.post(
        "/recommend",
        json={
            "location": "Banashankari",
            "budget": "medium",
            "use_llm": True,
        },
    )
    assert response.status_code == 502
    assert "simulated failure" in response.json()["detail"]


def test_recommend_mocked_llm_success(client: TestClient, monkeypatch):
    path = get_settings().data_path
    if not path.exists():
        pytest.skip("Processed store missing")

    def _fake_recommend(prefs, **_kwargs):
        return RecommendationResponse(
            query={"location": "Banashankari", "budget": "medium"},
            summary="Mock summary",
            results=[
                RecommendationItem(
                    rank=1,
                    id="r_mock",
                    name="Mock Place",
                    cuisine="Italian",
                    rating=4.5,
                    estimated_cost=600,
                    location="Banashankari",
                    explanation="Because tests.",
                    url=None,
                )
            ],
            hints=[],
            meta={
                "candidates_considered": 1,
                "llm_used": True,
                "fallback": False,
                "empty": False,
            },
        )

    monkeypatch.setattr("src.api.main.recommend", _fake_recommend)
    response = client.post(
        "/recommend",
        json={"location": "Banashankari", "budget": "medium", "use_llm": True},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["summary"] == "Mock summary"
    assert body["results"][0]["name"] == "Mock Place"
    assert body["meta"]["llm_used"] is True
