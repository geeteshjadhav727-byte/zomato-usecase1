"""Quick CLI demo: python -m src.filter --location Banashankari --budget medium."""

from __future__ import annotations

import argparse
import json
import sys

from src.filter.restaurant_filter import filter_restaurants
from src.preferences.schema import UserPreferences


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Filter restaurants by preferences")
    parser.add_argument("--location", required=True)
    parser.add_argument("--budget", required=True, choices=["low", "medium", "high"])
    parser.add_argument("--cuisine", default=None)
    parser.add_argument("--min-rating", type=float, default=None)
    parser.add_argument("--additional", default=None)
    parser.add_argument("--top-k", type=int, default=None)
    parser.add_argument("--limit", type=int, default=None, help="Override candidate_limit")
    args = parser.parse_args(argv)

    prefs = UserPreferences(
        location=args.location,
        budget=args.budget,
        cuisine=args.cuisine,
        min_rating=args.min_rating,
        additional_preferences=args.additional,
        top_k=args.top_k,
    )
    result = filter_restaurants(prefs, candidate_limit=args.limit)

    print(
        json.dumps(
            {
                "empty": result.empty,
                "total_matched": result.total_matched,
                "candidates_returned": result.candidates_returned,
                "hints": result.hints,
                "candidates": [c.model_dump(mode="json") for c in result.candidates],
            },
            indent=2,
        )
    )
    return 0 if not result.empty else 2


if __name__ == "__main__":
    sys.exit(main())
