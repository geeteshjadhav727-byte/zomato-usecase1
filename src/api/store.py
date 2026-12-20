"""Lazy singleton for the processed restaurant store."""

from __future__ import annotations

import logging
import threading
from pathlib import Path

import pandas as pd

from src.common.config import get_settings
from src.ingestion.build_store import load_store

logger = logging.getLogger(__name__)

_lock = threading.Lock()
_store: pd.DataFrame | None = None
_store_path: Path | None = None


class StoreUnavailableError(RuntimeError):
    """Raised when the processed Parquet store cannot be loaded."""


def get_store(*, force_reload: bool = False) -> pd.DataFrame:
    """Load the restaurant store once and reuse it across requests."""
    global _store, _store_path

    settings = get_settings()
    path = settings.data_path

    with _lock:
        if (
            not force_reload
            and _store is not None
            and _store_path == path
        ):
            return _store

        if not path.exists():
            raise StoreUnavailableError(
                f"Processed store not found at {path}. "
                "Run: python -m src.ingestion.build_store"
            )

        try:
            df = load_store(path)
        except Exception as exc:  # noqa: BLE001
            raise StoreUnavailableError(
                f"Failed to load restaurant store at {path}: {exc}"
            ) from exc

        _store = df
        _store_path = path
        logger.info("Loaded restaurant store (%s rows) from %s", f"{len(df):,}", path)
        return _store


def reset_store_cache() -> None:
    """Clear cached store (tests / reload)."""
    global _store, _store_path
    with _lock:
        _store = None
        _store_path = None


def list_locations(df: pd.DataFrame | None = None) -> list[str]:
    frame = df if df is not None else get_store()
    values = (
        pd.concat([frame["location"], frame["city"]], ignore_index=True)
        .dropna()
        .astype(str)
        .str.strip()
    )
    values = values[values != ""]
    return sorted(values.unique().tolist(), key=str.casefold)


def list_cuisines(df: pd.DataFrame | None = None) -> list[str]:
    frame = df if df is not None else get_store()
    exploded = frame["cuisines"].explode().dropna().astype(str).str.strip()
    exploded = exploded[exploded != ""]
    return sorted(exploded.unique().tolist(), key=str.casefold)
