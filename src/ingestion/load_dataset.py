"""Load the Zomato restaurant dataset from Hugging Face."""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from src.common.config import PROJECT_ROOT

logger = logging.getLogger(__name__)

HF_DATASET_ID = "ManikaSaini/zomato-restaurant-recommendation"
DEFAULT_RAW_CACHE = PROJECT_ROOT / "data" / "raw" / "zomato_raw.parquet"

REQUIRED_COLUMNS = [
    "name",
    "location",
    "listed_in(city)",
    "cuisines",
    "approx_cost(for two people)",
    "rate",
    "votes",
    "rest_type",
    "dish_liked",
    "online_order",
    "book_table",
    "listed_in(type)",
    "address",
    "url",
    "phone",
]


def load_raw_dataframe(
    *,
    dataset_id: str = HF_DATASET_ID,
    split: str = "train",
    cache_path: Path | None = DEFAULT_RAW_CACHE,
    use_cache: bool = True,
) -> pd.DataFrame:
    """
    Load the HF dataset as a DataFrame with required columns only.

    If ``use_cache`` and ``cache_path`` exist, reads the local Parquet cache
    instead of hitting Hugging Face (P1-01).
    """
    if use_cache and cache_path is not None and cache_path.exists():
        logger.info("Loading raw dataset from cache: %s", cache_path)
        df = pd.read_parquet(cache_path)
        return _select_columns(df)

    logger.info("Downloading dataset from Hugging Face: %s [%s]", dataset_id, split)
    # Imported here so the API can load the processed store without the datasets package.
    from datasets import load_dataset

    try:
        dataset = load_dataset(dataset_id, split=split)
    except Exception as exc:  # noqa: BLE001 — surface actionable message
        hint = ""
        if cache_path is not None:
            hint = f" If you have a cache, place it at {cache_path}."
        raise RuntimeError(
            f"Failed to load dataset '{dataset_id}' (split={split}): {exc}.{hint}"
        ) from exc

    df = dataset.to_pandas()
    df = _select_columns(df)

    if cache_path is not None:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        df.to_parquet(cache_path, index=False)
        logger.info("Cached raw dataset to %s (%s rows)", cache_path, f"{len(df):,}")

    return df


def _select_columns(df: pd.DataFrame) -> pd.DataFrame:
    missing = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing:
        raise RuntimeError(
            "Dataset is missing required columns: "
            + ", ".join(missing)
            + ". Available: "
            + ", ".join(map(str, df.columns))
        )
    return df.loc[:, REQUIRED_COLUMNS].copy()
