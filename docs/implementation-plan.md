# Implementation Plan

## AI-Powered Restaurant Recommendation System (Zomato Use Case)

Phase-wise plan for building the system defined in [`problemStatement.md`](./problemStatement.md) and [`architecture.md`](./architecture.md).

Each phase has **goals**, **tasks**, **deliverables**, **acceptance criteria**, and **exit conditions**. Do not start the next phase until the previous exit conditions are met (unless noted as parallelizable).

---

## Overview

| Phase | Name | Maps to | Outcome |
| --- | --- | --- | --- |
| 0 | Project bootstrap | Foundation | Runnable repo skeleton + config |
| 1 | Data ingestion & store | Workflow 1 | Clean local restaurant store |
| 2 | Preferences & filtering | Workflow 2–3 (filter) | Deterministic candidate selection |
| 3 | LLM recommendation engine | Workflow 3–4 | Ranked + explained recommendations |
| 4 | API layer | Workflow 5 (backend) | HTTP contract for recommend/meta |
| 5 | User interface | Workflow 2 + 5 (frontend) | End-to-end demo UX |
| 6 | Hardening & polish | NFRs / risks | Tests, resilience, docs |

```mermaid
flowchart LR
  P0[Phase 0 Bootstrap] --> P1[Phase 1 Ingestion]
  P1 --> P2[Phase 2 Filter]
  P2 --> P3[Phase 3 LLM Engine]
  P3 --> P4[Phase 4 API]
  P4 --> P5[Phase 5 UI]
  P5 --> P6[Phase 6 Hardening]
  P2 -.->|can stub filter for early UI| P5
```

**Recommended MVP path:** Phases 0 → 5 (core demo). Phase 6 before sharing/demo day.

---

## Phase 0 — Project Bootstrap

**Goal:** Create a clean, runnable project skeleton that matches the architecture layout.

### Tasks

1. Initialize Python 3.11+ project (`requirements.txt` or `pyproject.toml`).
2. Create folder structure from architecture §10:
   - `src/ingestion`, `preferences`, `filter`, `prompt`, `recommender`, `api`, `ui`, `common`
   - `data/raw`, `data/processed`, `tests`, `docs`
3. Add `.env.example` with `LLM_API_KEY`, `LLM_MODEL`, `LLM_BASE_URL`, `DATA_PATH`, `CANDIDATE_LIMIT`, `DEFAULT_TOP_K`.
4. Add `.gitignore` (`.env`, `data/raw`, `__pycache__`, venv, IDE files).
5. Implement `src/common/config.py` (pydantic-settings) and empty package `__init__.py` files.
6. Write a short root `README.md` (setup + how to run later phases).

### Deliverables

- Repo skeleton
- Dependency list
- Config loader + `.env.example`
- README with setup instructions

### Acceptance criteria

- [ ] `python -c "from src.common.config import settings"` works (or equivalent import path)
- [ ] No secrets committed
- [ ] Folder layout matches architecture

### Exit condition

Developer can create a venv, install deps, and load config without errors.

---

## Phase 1 — Data Ingestion & Store

**Goal:** Load the Hugging Face Zomato dataset, clean it, and persist a normalized restaurant store.

**Depends on:** Phase 0  
**Maps to:** Problem statement §1 Data Ingestion · Architecture §5

### Tasks

1. Load `ManikaSaini/zomato-restaurant-recommendation` via `datasets`.
2. Select relevant columns (`name`, `location`, `listed_in(city)`, `cuisines`, `approx_cost(for two people)`, `rate`, `votes`, `rest_type`, `dish_liked`, `online_order`, `book_table`, `listed_in(type)`, `address`, `url`, `phone`).
3. Implement cleaners:
   - Parse `rate` → float (`NEW`/`-`/empty → null)
   - Parse cost → int (strip commas)
   - Split `cuisines` / `rest_type` / `dish_liked` into lists
   - Map cost → `budget_band` (`low` / `medium` / `high`)
   - Assign stable `id`
4. Deduplicate near-identical rows (e.g. same name + address).
5. Write `data/processed/restaurants.parquet` (or SQLite).
6. Add CLI entrypoint: `python -m src.ingestion.build_store`.
7. Log row counts before/after cleaning and null rates for rating/cost.

### Deliverables

- `src/ingestion/load_dataset.py`, `clean.py`, `build_store.py`
- Processed store under `data/processed/`
- Ingestion CLI

### Acceptance criteria

- [ ] Store rebuilds successfully from HF (or cached raw file)
- [ ] Normalized fields match architecture Restaurant model
- [ ] Budget bands assigned for rows with valid cost
- [ ] Sample query can load store and print 5 restaurants

### Exit condition

Processed store exists and is loadable in < a few seconds for filtering work.

### Suggested verification

```text
Row count after clean ≈ tens of thousands
Distinct locations and cuisines printable
No crash on null ratings/costs
```

---

## Phase 2 — Preferences & Filtering (Integration Layer — hard filters)

**Goal:** Accept user preferences and return a deterministic candidate set before any LLM call.

**Depends on:** Phase 1  
**Maps to:** Problem statement §2 User Input + §3 Integration Layer (filter) · Architecture §6–7.1

### Tasks

1. Define Pydantic models in `src/preferences/schema.py` / `src/common/models.py`:
   - `location`, `budget`, `cuisine?`, `min_rating?`, `additional_preferences?`, `top_k?`
2. Validate budget enum, clamp rating/`top_k`.
3. Implement `RestaurantFilter`:
   - Hard filters: location → budget → cuisine → min_rating
   - Sort by rating desc, votes desc
   - Slice to `CANDIDATE_LIMIT` (e.g. 15)
4. Return compact candidate dicts (architecture §7.2 payload shape).
5. Handle empty results with structured “no matches” response + optional hints.
6. Unit tests for filter edge cases (unknown location, strict rating, cuisine substring).

### Deliverables

- Preference schema
- Filter module
- Unit tests for filtering

### Acceptance criteria

- [ ] Given known Bangalore locality + medium budget, returns non-empty candidates (when data supports it)
- [ ] Cuisine and min_rating narrow results correctly
- [ ] Candidate payloads exclude bulky fields (no full `reviews_list`)
- [ ] Invalid preferences raise clear validation errors

### Exit condition

Filter can be called from a script/REPL and returns stable candidate lists for fixed inputs.

---

## Phase 3 — LLM Recommendation Engine

**Goal:** Rank filtered candidates with an LLM, attach explanations/summary, and fall back heuristically on failure.

**Depends on:** Phase 2  
**Maps to:** Problem statement §3 (prompt) + §4 Recommendation Engine · Architecture §7.3–8

### Tasks

1. Create prompt templates (`src/prompt/templates.py`, `builder.py`):
   - System: recommender role; only use provided candidates; strict JSON output
   - User: preferences + candidate JSON + rank/`top_k` instructions
2. Implement LLM client (`src/recommender/llm_client.py`) using env config.
3. Implement ranker:
   - Call LLM
   - Parse JSON
   - Drop unknown IDs
   - Merge explanations onto restaurant records
4. Implement heuristic fallback (`fallback.py`) using rating/votes/cuisine overlap.
5. Wire orchestration: filter → prompt → LLM → validate → present (or fallback).
6. Add tests with mocked LLM responses (valid, invalid JSON, hallucinated IDs).

### Deliverables

- Prompt builder
- LLM client + ranker + fallback
- Orchestration function e.g. `recommend(preferences) -> RecommendationResponse`
- Mocked unit tests

### Acceptance criteria

- [ ] Happy path returns ranked list with name, cuisine, rating, cost, explanation
- [ ] Optional summary string present when model returns it
- [ ] Invalid/hallucinated LLM output triggers fallback without crashing
- [ ] Fallback still returns `top_k` (or fewer if not enough candidates)
- [ ] Soft preferences only influence LLM ranking, not hard filters

### Exit condition

End-to-end recommend works from a Python script with a real or mocked LLM.

---

## Phase 4 — API Layer

**Goal:** Expose a typed HTTP API for recommendations and UI metadata.

**Depends on:** Phase 3  
**Maps to:** Problem statement §5 (backend delivery) · Architecture §9, §11

### Tasks

1. Create FastAPI app (`src/api/main.py`).
2. Implement endpoints:
   - `GET /health`
   - `GET /meta/locations`
   - `GET /meta/cuisines`
   - `POST /recommend`
3. Load processed store once at startup (or lazy singleton).
4. Map domain models ↔ request/response JSON (architecture §6.1, §9.1).
5. Return `meta` flags: `candidates_considered`, `llm_used`, `fallback`.
6. Add basic error handling (422 validation, 503 if store missing).
7. Document endpoints in README (or OpenAPI via FastAPI docs).

### Deliverables

- FastAPI service
- OpenAPI-visible contracts
- Run instructions (`uvicorn ...`)

### Acceptance criteria

- [ ] `/health` returns 200
- [ ] `/meta/*` returns non-empty lists from the store
- [ ] `POST /recommend` returns problem-statement display fields
- [ ] Empty filter results return a clear empty payload (not 500)
- [ ] Swagger UI usable for manual testing

### Exit condition

API alone can demonstrate the full recommend flow via Swagger/curl.

---

## Phase 5 — User Interface (Output Display)

**Goal:** Let a user enter preferences and see recommendation cards with AI explanations.

**Depends on:** Phase 4 (preferred) — or Phase 3 via in-process calls for a Streamlit MVP  
**Maps to:** Problem statement §2 + §5 · Architecture §9.2

### Tasks

1. Build UI (Streamlit recommended for speed, or React/Next.js consuming the API).
2. Preference form:
   - Location (text or dropdown from `/meta/locations`)
   - Budget (low/medium/high)
   - Cuisine
   - Minimum rating
   - Additional preferences (free text)
3. On submit, call `/recommend` (or in-process orchestrator).
4. Render:
   - Optional AI summary
   - Cards/rows: rank, name, cuisine, rating, estimated cost, explanation
   - Empty state with guidance to relax filters
5. Show subtle status if fallback was used (optional).
6. Basic loading and error states.

### Deliverables

- `src/ui/app.py` (or `frontend/`)
- UI run instructions in README

### Acceptance criteria

- [ ] User can complete a full preference → results flow without using the API docs
- [ ] All five display fields from the problem statement are visible
- [ ] Empty and error states are understandable
- [ ] Works on desktop; usable on a laptop viewport

### Exit condition

A non-technical demo of the Zomato use case is possible in one command (API + UI or single Streamlit app).

---

## Phase 6 — Hardening & Polish

**Goal:** Make the system reliable, observable, and demo-ready.

**Depends on:** Phase 5  
**Maps to:** Architecture §13–14 and extension readiness

### Tasks

1. **Tests**
   - Expand unit tests: ingestion parsers, filter matrix, prompt builder, fallback
   - Add API integration tests with mocked LLM
2. **Resilience**
   - Progressive filter relaxation (drop cuisine → lower min_rating → widen budget)
   - Timeouts/retries for LLM client
3. **Observability**
   - Structured logs: filter counts, LLM latency, fallback rate
4. **Cost/latency**
   - Enforce candidate limit
   - Optional simple cache keyed by preference hash
5. **Security hygiene**
   - Prompt-injection guidance in system prompt
   - Confirm `.env` not committed; sanitize logs
6. **Docs**
   - Update README: architecture link, phase status, demo script
   - Sample preference queries that produce good demos

### Deliverables

- Test suite with meaningful coverage of core paths
- Logging + relaxation behavior
- Demo-ready README

### Acceptance criteria

- [ ] Core tests pass in CI or local `pytest`
- [ ] LLM outage still returns heuristic recommendations
- [ ] Over-strict filters either relax or explain how to broaden search
- [ ] README alone is enough to set up and demo

### Exit condition

Project is stable for demo, review, or handoff.

---

## Parallelization Notes

| Workstream | Can start after | Notes |
| --- | --- | --- |
| UI wireframes / Streamlit shell | Phase 0 | Mock JSON until API ready |
| Prompt drafting | Phase 0 | Finalize against real candidates in Phase 3 |
| Meta endpoint stubs | Phase 1 | Need store for real distinct values |
| Heuristic fallback | Phase 2 | Independent of LLM provider choice |

---

## Definition of Done (project-level)

The project is complete when all are true:

1. HF dataset is ingested into a local normalized store.
2. User preferences (location, budget, cuisine, rating, additional text) are collected.
3. Hard filters produce a small candidate set.
4. LLM ranks candidates and explains each pick (with summary optional).
5. UI/API shows name, cuisine, rating, estimated cost, and AI explanation.
6. Fallback works if the LLM fails.
7. README documents setup, config, and how to run ingestion + app.

---

## Suggested Demo Script (after Phase 5+)

1. Rebuild store: `python -m src.ingestion.build_store`
2. Start API: `uvicorn src.api.main:app --reload`
3. Start UI: `streamlit run src/ui/app.py`
4. Try preferences such as:
   - Location: `Banashankari`, Budget: `medium`, Cuisine: `Italian`, Min rating: `4.0`
   - Same location, Cuisine: `North Indian`, additional: `family-friendly`
5. Show one empty-filter case, then relax filters.

---

## Out of Scope for This Plan (post-MVP)

Track separately after Phase 6 if needed (architecture §16):

- Embeddings / semantic search
- User history personalization
- Map geocoding
- Multi-city datasets beyond Bangalore localities in the source data
- Streaming LLM UI
- A/B quality evaluation harness

---

## Phase Checklist (quick tracker)

- [x] **Phase 0** Bootstrap
- [x] **Phase 1** Ingestion & store
- [x] **Phase 2** Preferences & filter
- [x] **Phase 3** LLM engine + fallback
- [x] **Phase 4** API
- [x] **Phase 5** UI
- [ ] **Phase 6** Hardening & polish
