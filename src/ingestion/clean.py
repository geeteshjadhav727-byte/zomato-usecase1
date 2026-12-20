"""Clean and normalize raw Zomato restaurant rows."""

from __future__ import annotations

import hashlib
import logging
import math
import re
from typing import Any

import pandas as pd

logger = logging.getLogger(__name__)

BUDGET_LOW_MAX = 400
BUDGET_MEDIUM_MAX = 800

_RATE_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*(?:/\s*5)?\s*$")
_NON_DIGIT_RE = re.compile(r"[^\d]")


def parse_rating(value: Any) -> float | None:
    """Parse rate strings like ``4.1/5``; ``NEW``/``-``/empty → None."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    text = str(value).strip()
    if not text or text.upper() in {"NEW", "-", "NAN", "NONE", "NULL"}:
        return None
    match = _RATE_RE.match(text)
    if not match:
        return None
    rating = float(match.group(1))
    if rating < 0 or rating > 5:
        return None
    return rating


def parse_cost(value: Any) -> int | None:
    """Parse cost-for-two; strip commas and currency noise."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if math.isnan(float(value)):
            return None
        return int(value)

    text = str(value).strip()
    if not text or text.upper() in {"NAN", "NONE", "NULL", "-"}:
        return None
    digits = _NON_DIGIT_RE.sub("", text)
    if not digits:
        return None
    try:
        return int(digits)
    except ValueError:
        return None


def parse_votes(value: Any) -> int:
    """Normalize votes to a non-negative int."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return 0
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return max(0, int(value))
    text = str(value).strip().replace(",", "")
    if not text:
        return 0
    try:
        return max(0, int(float(text)))
    except ValueError:
        return 0


def split_list_field(value: Any, *, title_case: bool = True) -> list[str]:
    """Split comma-separated fields into trimmed tokens."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return []
    if isinstance(value, list):
        parts = [str(item) for item in value]
    else:
        parts = str(value).split(",")

    tokens: list[str] = []
    seen: set[str] = set()
    for part in parts:
        token = part.strip()
        if not token or token.lower() in {"nan", "none", "null"}:
            continue
        if title_case:
            token = token.title()
        key = token.casefold()
        if key in seen:
            continue
        seen.add(key)
        tokens.append(token)
    return tokens


def budget_band(cost: int | None) -> str | None:
    """Map cost-for-two (INR) to low / medium / high."""
    if cost is None:
        return None
    if cost <= BUDGET_LOW_MAX:
        return "low"
    if cost <= BUDGET_MEDIUM_MAX:
        return "medium"
    return "high"


def parse_yes_no(value: Any) -> bool | None:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    if isinstance(value, bool):
        return value
    text = str(value).strip().casefold()
    if text in {"yes", "y", "true", "1"}:
        return True
    if text in {"no", "n", "false", "0"}:
        return False
    return None


def stable_restaurant_id(name: str, address: str) -> str:
    """Stable id from name + address (collision-resistant hex prefix)."""
    payload = f"{name.casefold().strip()}|{address.casefold().strip()}".encode("utf-8")
    digest = hashlib.sha256(payload).hexdigest()[:16]
    return f"r_{digest}"


def _as_str(value: Any) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    text = str(value).strip()
    if text.lower() in {"nan", "none", "null"}:
        return ""
    return text


def clean_restaurants(raw: pd.DataFrame) -> pd.DataFrame:
    """
    Normalize raw HF rows into the architecture Restaurant model.

    Drops rows with missing name, or with both location and city empty.
    Deduplicates on name + address (keeps highest votes, then rating).
    """
    before = len(raw)
    records: list[dict[str, Any]] = []

    # to_dict keeps columns like listed_in(city); itertuples would mangle them
    for row in raw.to_dict(orient="records"):
        name = _as_str(row.get("name"))
        location = _as_str(row.get("location"))
        city = _as_str(row.get("listed_in(city)"))
        address = _as_str(row.get("address"))

        if not name:
            continue
        if not location and not city:
            continue

        cost = parse_cost(row.get("approx_cost(for two people)"))
        rating = parse_rating(row.get("rate"))
        votes = parse_votes(row.get("votes"))

        records.append(
            {
                "id": stable_restaurant_id(name, address),
                "name": name,
                "address": address or None,
                "location": location or None,
                "city": city or None,
                "cuisines": split_list_field(row.get("cuisines")),
                "cost_for_two": cost,
                "budget_band": budget_band(cost),
                "rating": rating,
                "votes": votes,
                "rest_types": split_list_field(row.get("rest_type")),
                "dishes_liked": split_list_field(
                    row.get("dish_liked"), title_case=False
                ),
                "online_order": parse_yes_no(row.get("online_order")),
                "book_table": parse_yes_no(row.get("book_table")),
                "listed_type": _as_str(row.get("listed_in(type)")) or None,
                "url": _as_str(row.get("url")) or None,
                "phone": _as_str(row.get("phone")) or None,
            }
        )

    if not records:
        raise RuntimeError(
            "Cleaning produced zero rows. Aborting so an empty store is not published."
        )

    df = pd.DataFrame.from_records(records)

    # Prefer richer duplicates: higher votes, then rating, then non-null cost
    df["_rating_fill"] = df["rating"].fillna(-1.0)
    df["_cost_fill"] = df["cost_for_two"].fillna(-1)
    df = df.sort_values(
        by=["votes", "_rating_fill", "_cost_fill"],
        ascending=[False, False, False],
        kind="mergesort",
    )
    before_dedup = len(df)
    df = df.drop_duplicates(subset=["id"], keep="first")
    df = df.drop(columns=["_rating_fill", "_cost_fill"]).reset_index(drop=True)

    rating_null_rate = float(df["rating"].isna().mean())
    cost_null_rate = float(df["cost_for_two"].isna().mean())

    logger.info(
        "Cleaning summary: raw=%s kept=%s after_dedup=%s "
        "rating_null=%.1f%% cost_null=%.1f%%",
        f"{before:,}",
        f"{before_dedup:,}",
        f"{len(df):,}",
        100 * rating_null_rate,
        100 * cost_null_rate,
    )

    return df
