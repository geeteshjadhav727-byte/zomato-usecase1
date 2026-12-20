"""Dataset loading, cleaning, and store build (Phase 1)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from src.ingestion.build_store import build_store, load_store
    from src.ingestion.clean import clean_restaurants
    from src.ingestion.load_dataset import load_raw_dataframe

__all__ = [
    "build_store",
    "clean_restaurants",
    "load_raw_dataframe",
    "load_store",
]


def __getattr__(name: str) -> Any:
    if name in {"build_store", "load_store"}:
        from src.ingestion import build_store as build_store_mod

        return getattr(build_store_mod, name)
    if name == "clean_restaurants":
        from src.ingestion.clean import clean_restaurants

        return clean_restaurants
    if name == "load_raw_dataframe":
        from src.ingestion.load_dataset import load_raw_dataframe

        return load_raw_dataframe
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
