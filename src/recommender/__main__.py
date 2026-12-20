"""CLI: python -m src.recommender --location Banashankari --budget medium."""

from __future__ import annotations

import argparse
import json
import logging
import sys

from src.recommender.llm_client import LLMError
from src.recommender.ranker import recommend

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Recommend restaurants (filter + Groq LLM)")
    parser.add_argument("--location", required=True)
    parser.add_argument("--budget", required=True, choices=["low", "medium", "high"])
    parser.add_argument("--cuisine", default=None)
    parser.add_argument("--min-rating", type=float, default=None)
    parser.add_argument("--additional", default=None)
    parser.add_argument("--top-k", type=int, default=None)
    parser.add_argument(
        "--no-llm",
        action="store_true",
        help="Force heuristic ranking (no API key needed)",
    )
    args = parser.parse_args(argv)

    try:
        response = recommend(
            {
                "location": args.location,
                "budget": args.budget,
                "cuisine": args.cuisine,
                "min_rating": args.min_rating,
                "additional_preferences": args.additional,
                "top_k": args.top_k,
            },
            use_llm=not args.no_llm,
        )
    except LLMError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(response.model_dump(mode="json"), indent=2))
    if response.meta.get("empty"):
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
