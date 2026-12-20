"""FastAPI application — Phase 4 API layer."""

from __future__ import annotations

import logging
import mimetypes
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from src.common.config import PROJECT_ROOT
from src.api.schemas import (
    ErrorResponse,
    HealthResponse,
    MetaListResponse,
    RecommendApiResponse,
    RecommendRequest,
)
from src.api.store import (
    StoreUnavailableError,
    get_store,
    list_cuisines,
    list_locations,
)
from src.filter.restaurant_filter import RestaurantFilter
from src.recommender.llm_client import LLMConfigError, LLMError
from src.recommender.ranker import recommend

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        get_store()
        logger.info("Restaurant store warm-loaded at startup")
    except StoreUnavailableError as exc:
        logger.warning("Store not available at startup: %s", exc)
    yield


app = FastAPI(
    title="Zomato AI Restaurant Recommender",
    description=(
        "Filter a Zomato restaurant store by preferences, then rank and explain "
        "with Groq LLM. See docs/architecture.md for design."
    ),
    version="0.4.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(StoreUnavailableError)
async def store_unavailable_handler(_request: Any, exc: StoreUnavailableError):
    return JSONResponse(
        status_code=503,
        content={"detail": str(exc)},
    )


@app.exception_handler(LLMConfigError)
async def llm_config_handler(_request: Any, exc: LLMConfigError):
    return JSONResponse(
        status_code=503,
        content={"detail": str(exc)},
    )


@app.exception_handler(LLMError)
async def llm_error_handler(_request: Any, exc: LLMError):
    return JSONResponse(
        status_code=502,
        content={"detail": str(exc)},
    )


@app.get("/health", response_model=HealthResponse, tags=["system"])
def health() -> HealthResponse:
    try:
        df = get_store()
        return HealthResponse(
            status="ok",
            store_loaded=True,
            store_rows=len(df),
        )
    except StoreUnavailableError as exc:
        return HealthResponse(
            status="degraded",
            store_loaded=False,
            store_rows=None,
            detail=str(exc),
        )


@app.get(
    "/meta/locations",
    response_model=MetaListResponse,
    responses={503: {"model": ErrorResponse}},
    tags=["meta"],
)
def meta_locations(
    q: str | None = Query(default=None, description="Optional case-insensitive filter"),
) -> MetaListResponse:
    items = list_locations()
    if q:
        needle = q.casefold()
        items = [item for item in items if needle in item.casefold()]
    return MetaListResponse(items=items, count=len(items))


@app.get(
    "/meta/cuisines",
    response_model=MetaListResponse,
    responses={503: {"model": ErrorResponse}},
    tags=["meta"],
)
def meta_cuisines(
    q: str | None = Query(default=None, description="Optional case-insensitive filter"),
) -> MetaListResponse:
    items = list_cuisines()
    if q:
        needle = q.casefold()
        items = [item for item in items if needle in item.casefold()]
    return MetaListResponse(items=items, count=len(items))


@app.post(
    "/recommend",
    response_model=RecommendApiResponse,
    responses={
        502: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
    tags=["recommend"],
)
def post_recommend(body: RecommendRequest) -> RecommendApiResponse:
    try:
        store = get_store()
    except StoreUnavailableError:
        raise

    restaurant_filter = RestaurantFilter(store=store)
    prefs = body.model_dump(exclude={"use_llm"})
    use_llm = body.use_llm

    try:
        result = recommend(
            prefs,
            restaurant_filter=restaurant_filter,
            use_llm=use_llm,
        )
    except (LLMConfigError, LLMError):
        raise
    except Exception as exc:  # noqa: BLE001
        logger.exception("Unexpected recommend failure")
        raise HTTPException(status_code=500, detail="Internal recommendation error") from exc

    return RecommendApiResponse(
        query=result.query,
        summary=result.summary,
        results=result.results,
        hints=result.hints,
        meta=result.meta,
    )


UI_DIR = PROJECT_ROOT / "src" / "ui" / "static"

# Windows may register .js as text/plain, which browsers can reject for scripts.
mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("image/webp", ".webp")


@app.get("/", include_in_schema=False)
def ui_index() -> FileResponse:
    """Serve the desktop web UI."""
    return FileResponse(UI_DIR / "index.html")


if UI_DIR.is_dir():
    app.mount("/", StaticFiles(directory=UI_DIR), name="ui")
