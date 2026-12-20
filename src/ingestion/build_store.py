"""Build the processed restaurant Parquet store (CLI entrypoint)."""

from __future__ import annotations

import argparse
import logging
import sys
import tempfile
from pathlib import Path

import pandas as pd

from src.common.config import PROJECT_ROOT, get_settings
from src.ingestion.clean import clean_restaurants
from src.ingestion.load_dataset import DEFAULT_RAW_CACHE, load_raw_dataframe

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger(__name__)


def load_store(path: Path | None = None) -> pd.DataFrame:
    """Load the processed restaurant store."""
    store_path = path or get_settings().data_path
    if not store_path.exists():
        raise FileNotFoundError(
            f"Processed store not found at {store_path}. "
            "Run: python -m src.ingestion.build_store"
        )
    return pd.read_parquet(store_path)


def write_store(df: pd.DataFrame, path: Path) -> Path:
    """Atomically write Parquet (temp file in same directory, then replace)."""
    if df.empty:
        raise RuntimeError("Refusing to write an empty restaurant store.")

    path = path.resolve()
    path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.NamedTemporaryFile(
        mode="wb",
        suffix=".parquet",
        prefix="restaurants_",
        dir=path.parent,
        delete=False,
    ) as tmp:
        tmp_path = Path(tmp.name)

    try:
        df.to_parquet(tmp_path, index=False)
        tmp_path.replace(path)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise

    logger.info("Wrote processed store: %s (%s rows)", path, f"{len(df):,}")
    return path


def build_store(
    *,
    output_path: Path | None = None,
    use_cache: bool = True,
    refresh_cache: bool = False,
) -> Path:
    """Load → clean → write processed store. Returns output path."""
    settings = get_settings()
    dest = (output_path or settings.data_path).resolve()

    if refresh_cache and DEFAULT_RAW_CACHE.exists():
        logger.info("Removing raw cache for refresh: %s", DEFAULT_RAW_CACHE)
        DEFAULT_RAW_CACHE.unlink()

    raw = load_raw_dataframe(use_cache=use_cache and not refresh_cache)
    logger.info("Raw rows loaded: %s", f"{len(raw):,}")

    cleaned = clean_restaurants(raw)
    write_store(cleaned, dest)
    return dest


def _print_sample(df: pd.DataFrame, n: int = 5) -> None:
    cols = [
        "id",
        "name",
        "location",
        "city",
        "cuisines",
        "cost_for_two",
        "budget_band",
        "rating",
        "votes",
    ]
    sample = df.loc[:, [c for c in cols if c in df.columns]].head(n)
    print("\nSample restaurants:")
    print(sample.to_string(index=False))
    print(f"\nDistinct locations: {df['location'].nunique(dropna=True):,}")
    cuisine_count = (
        df["cuisines"].explode().dropna().nunique() if len(df) else 0
    )
    print(f"Distinct cuisines:   {cuisine_count:,}")
    print(f"Budget band counts:\n{df['budget_band'].value_counts(dropna=False).to_string()}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build the processed Zomato restaurant Parquet store."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Output Parquet path (default: DATA_PATH from settings)",
    )
    parser.add_argument(
        "--no-cache",
        action="store_true",
        help="Do not read existing raw cache (still writes a new cache)",
    )
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="Delete raw cache and re-download from Hugging Face",
    )
    parser.add_argument(
        "--sample",
        type=int,
        default=5,
        help="Print N sample rows after build (default: 5)",
    )
    args = parser.parse_args(argv)

    try:
        dest = build_store(
            output_path=args.output,
            use_cache=not args.no_cache,
            refresh_cache=args.refresh,
        )
        df = load_store(dest)
        if args.sample > 0:
            _print_sample(df, n=args.sample)
        print(f"\nDone. Store ready at: {dest}")
        print(f"Project root: {PROJECT_ROOT}")
        return 0
    except Exception as exc:  # noqa: BLE001
        logger.exception("Store build failed: %s", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
