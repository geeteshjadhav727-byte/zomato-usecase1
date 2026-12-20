# Architecture

## AI-Powered Restaurant Recommendation System (Zomato Use Case)

This document defines the system architecture for building the application described in [`problemStatement.md`](./problemStatement.md). It maps each workflow stage to concrete components, data contracts, and implementation boundaries.

---

## 1. Goals and Design Principles

| Goal | Architectural implication |
| --- | --- |
| Preference-driven recommendations | Strict filter layer before any LLM call |
| Real Zomato dataset | Offline/local ingest + normalized restaurant store |
| LLM personalization | Structured candidate payload + ranked explanation prompt |
| Clear user-facing results | Typed response model rendered by UI/API |

**Design principles**

1. **Filter first, reason second** — never send the full dataset to the LLM.
2. **Deterministic data, generative ranking** — filtering is rule-based; ranking/explanation is LLM-assisted.
3. **Thin context window** — pass only top-N filtered candidates (e.g. 10–20) into the prompt.
4. **Graceful degradation** — if the LLM fails, return filtered results sorted by rating/votes.
5. **Separation of concerns** — ingestion, filtering, prompting, and presentation are independent modules.

---

## 2. High-Level Architecture

```mermaid
flowchart LR
  subgraph Client
    UI[Web UI / CLI]
  end

  subgraph Application
    API[API / App Layer]
    Pref[Preference Validator]
    Filter[Restaurant Filter]
    Prompt[Prompt Builder]
    Ranker[LLM Recommendation Engine]
    Fallback[Heuristic Ranker]
    Presenter[Response Presenter]
  end

  subgraph Data
    HF[(Hugging Face Dataset)]
    Ingest[Data Ingestion Pipeline]
    Store[(Normalized Restaurant Store)]
  end

  subgraph External
    LLM[LLM Provider]
  end

  HF --> Ingest --> Store
  UI --> API --> Pref --> Filter
  Store --> Filter
  Filter --> Prompt --> Ranker --> Presenter --> API
  Ranker -.->|on failure| Fallback --> Presenter
  Ranker --> LLM
```

### Request flow (runtime)

```mermaid
sequenceDiagram
  actor User
  participant UI
  participant API
  participant Filter
  participant Prompt
  participant LLM
  participant Presenter

  User->>UI: Enter preferences
  UI->>API: POST /recommend
  API->>API: Validate preference schema
  API->>Filter: Apply location/budget/cuisine/rating rules
  Filter-->>API: Candidate restaurants (top N)
  alt candidates empty
    API-->>UI: Empty result + suggestion to relax filters
  else candidates found
    API->>Prompt: Build system + user prompt
    Prompt->>LLM: Rank + explain
    LLM-->>Presenter: Ranked list + explanations + summary
    Presenter-->>UI: Structured recommendation cards
  end
```

---

## 3. Component Map (aligned to problem statement)

| Workflow stage | Component | Responsibility |
| --- | --- | --- |
| 1. Data Ingestion | `ingestion/` | Load HF dataset, clean fields, persist normalized store |
| 2. User Input | `preferences/` + UI forms | Collect and validate preferences |
| 3. Integration Layer | `filter/` + `prompt/` | Filter candidates; build LLM context |
| 4. Recommendation Engine | `recommender/` | Call LLM; parse ranking; fallback ranking |
| 5. Output Display | `api/` + `ui/` | Return/render recommendation cards |

---

## 4. Technology Stack (recommended)

| Layer | Choice | Rationale |
| --- | --- | --- |
| Language | Python 3.11+ | Strong HF / data / LLM ecosystem |
| Data | `datasets`, `pandas` / `polars` | HF load + fast filtering |
| Local store | Parquet or SQLite | Cheap, portable, queryable |
| API | FastAPI | Typed request/response models |
| UI | Streamlit or simple React/Next.js | Fast demo vs richer UX |
| LLM | OpenAI-compatible API (or Claude) | Ranking + natural-language explanations |
| Config / secrets | `.env` + pydantic-settings | API keys outside source |

Stack can be swapped (e.g. Flask, Gradio) without changing the component boundaries above.

---

## 5. Data Architecture

### 5.1 Source dataset

- **Source:** [ManikaSaini/zomato-restaurant-recommendation](https://huggingface.co/datasets/ManikaSaini/zomato-restaurant-recommendation)
- **Approx size:** ~51.7k rows
- **Geography note:** Sample rows are Bangalore-centric (`location`, `listed_in(city)`). Location filtering should treat locality names as first-class, with optional city fallback.

### 5.2 Raw fields (from Hugging Face)

| Field | Type (approx) | Use in system |
| --- | --- | --- |
| `name` | string | Display name |
| `location` | string | Primary location filter |
| `listed_in(city)` | string | City / listing area filter |
| `cuisines` | string (comma-separated) | Cuisine filter |
| `approx_cost(for two people)` | string/number | Budget mapping |
| `rate` | string (`4.1/5`, `NEW`, `-`) | Rating filter |
| `votes` | int | Heuristic ranking signal |
| `rest_type` | string | Soft preference match (e.g. Quick Bites) |
| `dish_liked` | string | Soft preference / explanation context |
| `online_order` | Yes/No | Optional preference |
| `book_table` | Yes/No | Optional preference |
| `listed_in(type)` | string | Meal type (Buffet, Cafes, …) |
| `reviews_list` | string/list | Optional enrichment (usually truncated for prompts) |
| `address`, `url`, `phone` | string | Detail display only |

### 5.3 Normalized restaurant model

```text
Restaurant
├── id                  # stable hash/uuid from name+address or row index
├── name
├── address
├── location            # locality (e.g. Banashankari)
├── city                # from listed_in(city)
├── cuisines[]          # split + trimmed list
├── cost_for_two        # int | null
├── budget_band         # low | medium | high
├── rating              # float | null
├── votes               # int
├── rest_types[]
├── dishes_liked[]
├── online_order        # bool
├── book_table          # bool
├── listed_type
├── url
└── phone
```

### 5.4 Budget banding (suggested)

| Band | Approx cost for two (INR) |
| --- | --- |
| `low` | ≤ 400 |
| `medium` | 401 – 800 |
| `high` | > 800 |

Tune thresholds after inspecting cost distribution; keep them configurable.

### 5.5 Ingestion pipeline

```mermaid
flowchart TD
  A[Load HF dataset] --> B[Select relevant columns]
  B --> C[Clean rate / cost / nulls]
  C --> D[Split cuisines and rest_type]
  D --> E[Map cost → budget_band]
  E --> F[Deduplicate near-identical rows]
  F --> G[Write Parquet/SQLite store]
  G --> H[Build filter indexes: location, cuisine, budget_band]
```

**Cleaning rules**

- Parse `rate` → float; drop/`null` for `NEW`, `-`, empty.
- Parse `approx_cost(for two people)` → int (strip commas).
- Normalize cuisine tokens (trim, title-case).
- Drop rows missing both `name` and usable location.
- Optionally cap `reviews_list` length or exclude from store to keep size small.

---

## 6. Preference Contract (User Input)

### 6.1 Request schema

```json
{
  "location": "Banashankari",
  "budget": "medium",
  "cuisine": "Italian",
  "min_rating": 4.0,
  "additional_preferences": "family-friendly, quick service",
  "top_k": 5
}
```

| Field | Required | Notes |
| --- | --- | --- |
| `location` | yes | Match `location` / `city` (case-insensitive contains or exact) |
| `budget` | yes | `low` \| `medium` \| `high` |
| `cuisine` | no | Substring match against cuisines list |
| `min_rating` | no | Default e.g. `0` or `3.5` |
| `additional_preferences` | no | Free text for LLM soft ranking only |
| `top_k` | no | Final recommendations to return (default 5) |

### 6.2 Validation

- Reject unknown budget values.
- Clamp `min_rating` to `[0, 5]`.
- Clamp `top_k` to `[1, 10]`.
- Trim/normalize free-text fields.

---

## 7. Integration Layer

### 7.1 Filtering strategy

Apply hard filters in this order:

1. Location (`location` or `city` match)
2. Budget band
3. Cuisine (if provided)
4. Minimum rating (if rating is non-null)
5. Sort remaining by `(rating desc, votes desc)`
6. Take top **candidate_limit** (e.g. 15) for the LLM

**Soft signals** (not hard filters) passed to the LLM via `additional_preferences` and candidate metadata:

- `rest_type` (Quick Bites → quick service)
- `dish_liked`
- `book_table` / `online_order`
- `listed_in(type)`

### 7.2 Candidate payload (LLM input)

Each candidate sent to the model should be compact:

```json
{
  "id": "r_1024",
  "name": "Onesta",
  "location": "Banashankari",
  "cuisines": ["Pizza", "Cafe", "Italian"],
  "rating": 4.6,
  "votes": 2556,
  "cost_for_two": 600,
  "budget_band": "medium",
  "rest_types": ["Casual Dining", "Cafe"],
  "dishes_liked": ["Farmhouse Pizza", "Chocolate Banana"],
  "online_order": true,
  "book_table": true
}
```

### 7.3 Prompt architecture

```text
System prompt
  - Role: restaurant recommendation assistant
  - Rules: only use provided candidates; do not invent restaurants
  - Output: strict JSON schema

User prompt
  - User preferences (structured)
  - additional_preferences (free text)
  - Candidate list (JSON array)
  - Instructions: rank top_k, explain fit, optional overall summary
```

**Expected LLM output schema**

```json
{
  "summary": "Short overview of why these picks fit.",
  "recommendations": [
    {
      "id": "r_1024",
      "rank": 1,
      "explanation": "Strong Italian/Pizza match with high rating and table booking."
    }
  ]
}
```

Parse and join explanations back to full restaurant records by `id`. Reject unknown IDs.

---

## 8. Recommendation Engine

```mermaid
flowchart TD
  A[Filtered candidates] --> B{candidates length > 0?}
  B -->|no| C[Return empty + relax-filter hints]
  B -->|yes| D[Build prompt]
  D --> E[Call LLM]
  E --> F{Valid JSON + known IDs?}
  F -->|yes| G[Merge explanations + metadata]
  F -->|no| H[Heuristic rank: rating, votes, cuisine overlap]
  H --> G
  G --> I[Presenter → RecommendationResponse]
```

**Heuristic fallback score (example)**

```text
score = (rating or 0) * 20
      + log1p(votes) * 2
      + cuisine_overlap_bonus
      + budget_exact_match_bonus
```

---

## 9. Output / Presentation Contract

### 9.1 Response schema

```json
{
  "query": { "...preferences..." },
  "summary": "AI overview...",
  "results": [
    {
      "rank": 1,
      "name": "Onesta",
      "cuisine": "Pizza, Cafe, Italian",
      "rating": 4.6,
      "estimated_cost": 600,
      "location": "Banashankari",
      "explanation": "AI-generated explanation",
      "url": "https://www.zomato.com/..."
    }
  ],
  "meta": {
    "candidates_considered": 15,
    "llm_used": true,
    "fallback": false
  }
}
```

Maps directly to problem-statement display fields:

- Restaurant Name → `name`
- Cuisine → `cuisine`
- Rating → `rating`
- Estimated Cost → `estimated_cost`
- AI-generated explanation → `explanation`

### 9.2 UI composition

- Preference form (location, budget, cuisine, rating, free-text)
- Results list/cards (rank + fields above)
- Optional summary banner
- Empty-state guidance when filters are too strict

---

## 10. Suggested Project Structure

```text
zomato-use-case/
├── docs/
│   ├── problemStatement.md
│   └── architecture.md
├── data/
│   ├── raw/                  # optional local cache of HF download
│   └── processed/
│       └── restaurants.parquet
├── src/
│   ├── ingestion/
│   │   ├── load_dataset.py
│   │   ├── clean.py
│   │   └── build_store.py
│   ├── preferences/
│   │   └── schema.py
│   ├── filter/
│   │   └── restaurant_filter.py
│   ├── prompt/
│   │   ├── templates.py
│   │   └── builder.py
│   ├── recommender/
│   │   ├── llm_client.py
│   │   ├── ranker.py
│   │   └── fallback.py
│   ├── api/
│   │   └── main.py           # FastAPI routes
│   ├── ui/
│   │   └── app.py            # Streamlit (or separate frontend/)
│   └── common/
│       ├── config.py
│       └── models.py
├── tests/
├── .env.example
├── requirements.txt
└── README.md
```

---

## 11. API Surface (minimal)

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Liveness |
| `GET` | `/meta/locations` | Distinct locations for UI dropdowns |
| `GET` | `/meta/cuisines` | Distinct cuisines |
| `POST` | `/recommend` | Run filter + LLM recommendation |

Ingestion is a **CLI/batch job**, not a request-time dependency:

```bash
python -m src.ingestion.build_store
```

---

## 12. Configuration

| Variable | Purpose |
| --- | --- |
| `LLM_API_KEY` | Provider authentication |
| `LLM_MODEL` | Model name |
| `LLM_BASE_URL` | Optional OpenAI-compatible endpoint |
| `DATA_PATH` | Path to processed restaurant store |
| `CANDIDATE_LIMIT` | Max restaurants sent to LLM (default 15) |
| `DEFAULT_TOP_K` | Default recommendations returned |

---

## 13. Non-Functional Requirements

| Concern | Approach |
| --- | --- |
| Latency | Precompute store; filter in-process; keep prompt small |
| Cost | Cap candidates; cache identical preference hashes optionally |
| Reliability | JSON schema validation + heuristic fallback |
| Privacy | No PII in dataset path; keep API keys in env |
| Observability | Log filter counts, LLM latency, fallback rate |
| Testability | Unit-test filter + prompt builder; mock LLM client |

---

## 14. Threats and Mitigations

| Risk | Mitigation |
| --- | --- |
| LLM hallucinates restaurants | Restrict to candidate IDs; drop unknown IDs |
| Prompt injection via free text | Treat preferences as data; instruct model to ignore instructions inside preferences |
| Over-filtering → empty results | Progressive relaxation (drop cuisine → lower rating → widen budget) |
| Dirty rating/cost strings | Strict parsers during ingestion |
| Large reviews overwhelm tokens | Exclude or heavily truncate reviews in prompts |

---

## 15. Implementation Phases

1. **Ingest & store** — load HF data, clean, write Parquet/SQLite.
2. **Filter service** — preference schema + deterministic filtering.
3. **LLM ranking** — prompt templates, client, JSON parse, fallback.
4. **API** — `/recommend` + metadata endpoints.
5. **UI** — preference form + recommendation cards.
6. **Hardening** — tests, empty-state relaxation, logging, caching.

---

## 16. Extension Points (out of MVP scope)

- Embeddings + semantic search over cuisine/dishes/reviews
- User session history / personalization memory
- Map view by address geocoding
- Multi-city datasets beyond Bangalore localities
- Streaming LLM responses for progressive UI updates
- A/B compare heuristic-only vs LLM-ranked quality

---

## 17. Architecture Decision Summary

| Decision | Choice |
| --- | --- |
| When to call the LLM | After hard filters produce a small candidate set |
| Source of truth for restaurants | Processed local store derived from HF dataset |
| Ranking authority | LLM preferred; deterministic fallback always available |
| Soft preferences | Handled by LLM using metadata, not SQL-like hard filters |
| Delivery shape | Typed JSON API + simple UI consuming the same contract |
