# Zomato Use Case — AI Restaurant Recommendations

AI-powered restaurant recommendation service that filters a real Zomato dataset and uses an LLM to rank and explain suggestions.

## Docs

- [Problem statement](docs/problemStatement.md)
- [Architecture](docs/architecture.md)
- [Implementation plan](docs/implementation-plan.md)
- [Edge cases](docs/edge-case.md)
- [Deployment plan](docs/deployment-plan.md)

## Requirements

- Python **3.11+**
- (Later phases) LLM API key for ranking/explanations

## Setup (Phase 0)

```bash
cd "c:\projects\Zomato Use Case"

python -m venv .venv

# Windows PowerShell
.\.venv\Scripts\Activate.ps1

# macOS / Linux
# source .venv/bin/activate

pip install -U pip
pip install -r requirements-dev.txt
pip install -e .

copy .env.example .env   # Windows
# cp .env.example .env   # macOS / Linux
```

Edit `.env` when you reach Phase 3+ (LLM). Phase 0 only needs config to load.

### Verify config

```bash
python -c "from src.common.config import settings; print(settings.data_path); print(settings.candidate_limit)"
```

## Project layout

```text
├── docs/                 # Specs and plans
├── data/
│   ├── raw/              # Optional HF download cache
│   └── processed/        # restaurants.parquet (Phase 1)
├── src/
│   ├── common/           # config, shared models
│   ├── ingestion/        # Phase 1
│   ├── preferences/      # Phase 2
│   ├── filter/           # Phase 2
│   ├── prompt/           # Phase 3
│   ├── recommender/      # Phase 3
│   ├── api/              # Phase 4
│   └── ui/               # Phase 5
└── tests/
```

## Run commands

| Phase | Command |
| --- | --- |
| 1 Ingestion | `python -m src.ingestion.build_store` |
| 4 API | `uvicorn src.api.main:app --reload` |
| 5 UI | `uvicorn src.api.main:app --reload`, then open http://127.0.0.1:8000 |
| 5 UI (Streamlit host) | `streamlit run src/ui/app.py` |

## Configuration

See `.env.example`:

| Variable | Purpose |
| --- | --- |
| `LLM_API_KEY` | Provider authentication |
| `LLM_MODEL` | Model name |
| `LLM_BASE_URL` | Optional OpenAI-compatible endpoint |
| `DATA_PATH` | Processed restaurant store path |
| `CANDIDATE_LIMIT` | Max restaurants sent to the LLM |
| `DEFAULT_TOP_K` | Default recommendations returned |
| `API_BASE_URL` | FastAPI base URL for the web UI |

## Phase 1 — Build the restaurant store

```bash
python -m src.ingestion.build_store
```

Options: `--refresh` (re-download from Hugging Face), `--no-cache`, `--sample 5`.

## Phase 2 — Filter by preferences (no LLM)

```bash
python -m src.filter --location Banashankari --budget medium --cuisine Italian --min-rating 4.0
```

Or in Python:

```python
from src.filter import filter_restaurants

result = filter_restaurants({
    "location": "Banashankari",
    "budget": "medium",
    "cuisine": "Italian",
    "min_rating": 4.0,
})
print(result.total_matched, result.candidates[:3])
```

## Phase 3 — Rank + explain (Groq LLM)

Configured for **Groq** (`LLM_BASE_URL=https://api.groq.com/openai/v1`, model `openai/gpt-oss-120b`).

1. Open `.env` and paste your key: `LLM_API_KEY=gsk_...` ([Groq console](https://console.groq.com/keys)).
2. Run:

```bash
# Live Groq LLM (fails loudly if key missing / LLM errors)
python -m src.recommender --location Banashankari --budget medium --cuisine Italian --min-rating 4.0 --additional "family-friendly"

# Heuristic only (explicit; no API key)
python -m src.recommender --location Banashankari --budget medium --cuisine Italian --min-rating 4.0 --no-llm
```

```python
from src.recommender import recommend

response = recommend({
    "location": "Banashankari",
    "budget": "medium",
    "cuisine": "Italian",
    "min_rating": 4.0,
    "additional_preferences": "family-friendly",
})
print(response.summary)
for row in response.results:
    print(row.rank, row.name, row.explanation)
```

## Phase 4 — HTTP API

```bash
uvicorn src.api.main:app --reload
```

Then open Swagger UI: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Liveness + store status |
| `GET` | `/meta/locations` | Distinct locations (optional `?q=`) |
| `GET` | `/meta/cuisines` | Distinct cuisines (optional `?q=`) |
| `POST` | `/recommend` | Filter + rank (set `"use_llm": false` to skip Groq) |

Example:

```bash
curl -X POST http://127.0.0.1:8000/recommend -H "Content-Type: application/json" -d "{\"location\":\"Banashankari\",\"budget\":\"medium\",\"cuisine\":\"Italian\",\"min_rating\":4.0,\"top_k\":3,\"use_llm\":false}"
```

## Phase 5 — User interface

The web UI follows the desktop design in `stitch_zomato_ai_restaurant_recommender`: a dark two-column layout with the preference panel on the left and recommendations on the right.

Run the API. It also serves the web UI:

```bash
uvicorn src.api.main:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000).

The same interface is available through the previous Streamlit command:

```bash
streamlit run src/ui/app.py
```

Open the Streamlit URL (usually [http://localhost:8501](http://localhost:8501)).

The form loads locations/cuisines from `/meta/*`, posts preferences to `/recommend`, and shows:

- Optional AI summary
- Cards with rank, name, cuisine, rating, estimated cost, and explanation
- Empty-state guidance when filters are too strict
- A subtle notice when heuristic fallback was used

Optional: set `API_BASE_URL` in `.env`, or change **API base URL** under **Advanced options**, if the API is not on `http://127.0.0.1:8000`.

The UI also covers loading, no matches, inline location validation, API connection errors, unavailable dropdowns, and heuristic fallback.

### Demo preferences

| Location | Budget | Cuisine | Min rating | Additional |
| --- | --- | --- | --- | --- |
| Banashankari | medium | Italian | 4.0 | — |
| Banashankari | medium | North Indian | 4.0 | family-friendly |

## Status

- [x] Phase 0 — Project bootstrap
- [x] Phase 1 — Data ingestion & store
- [x] Phase 2 — Preferences & filtering
- [x] Phase 3 — LLM recommendation engine
- [x] Phase 4 — API layer
- [x] Phase 5 — User interface
- [ ] Phase 6 — Hardening & polish
