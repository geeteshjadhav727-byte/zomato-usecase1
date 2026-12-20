# Deployment Plan — Vercel

## AI-Powered Restaurant Recommendation System (Zomato Use Case)

Plan for deploying this project to [Vercel](https://vercel.com) as one FastAPI application that serves both the JSON API and the web UI.

Related docs: [architecture](./architecture.md), [implementation plan](./implementation-plan.md), [edge cases](./edge-case.md).

This document is the deployment plan. The configuration files and repository changes described here still need to be applied before the first deployment.

---

## 1. Goal

Publish the recommender at a public HTTPS URL where a visitor can:

1. Open the web UI.
2. Load locations and cuisines from the processed restaurant store.
3. Submit preferences and receive ranked recommendations with AI explanations from Groq.
4. Use heuristic ranking by turning off **Use LLM ranking**.
5. Inspect the API through `/docs`.

Success means the deployed UI and API behave like the local command:

```bash
uvicorn src.api.main:app --reload
```

---

## 2. Deployment Decision

Deploy the **FastAPI app** in `src/api/main.py`. That app already exposes the API and serves the static UI from `src/ui/static/`.

| Option | Decision | Reason |
| --- | --- | --- |
| FastAPI app served by Vercel’s Python runtime | **Use this** | Vercel runs a FastAPI app as one function. The same app serves `/`, `/health`, `/meta/*`, `/recommend`, `/docs`, and the UI assets. |
| Streamlit (`streamlit run src/ui/app.py`) | Do not deploy | Streamlit needs a long-running server and WebSocket session. Vercel Functions are request-based. The Streamlit page is only a host for the same static UI. |
| Separate frontend and backend projects | Not needed | The UI calls the API on the same origin when it is served by FastAPI. |
| Build the restaurant store on every request | Do not do this | Ingestion downloads from Hugging Face and writes files. The function filesystem is read-only except `/tmp`, and `/tmp` does not persist across instances. |

Vercel references used for this plan:

- [Deploy a FastAPI App on Vercel](https://vercel.com/docs/frameworks/backend/fastapi)
- [Using the Python Runtime with Vercel Functions](https://vercel.com/docs/functions/runtimes/python)
- [Vercel Functions Limits](https://vercel.com/docs/functions/limitations)

### Target request flow

```text
Browser
  │
  ▼
https://<project>.vercel.app
  │
  ▼
Vercel Python Function
  └── FastAPI: src.api.main:app
        ├── GET  /                    → src/ui/static/index.html
        ├── GET  /styles.css, /app.js, /animations.js
        ├── GET  /vendor/gsap.min.js, /vendor/SplitText.min.js, /images/*
        ├── GET  /health
        ├── GET  /meta/locations
        ├── GET  /meta/cuisines
        ├── POST /recommend           → filter store → Groq ranking
        ├── GET  /docs
        └── reads data/processed/restaurants.parquet
                                      └── HTTPS → https://api.groq.com/openai/v1
```

---

## 3. Current Project State Relevant to Deployment

| Item | Current state | Deployment impact |
| --- | --- | --- |
| API entrypoint | `app` is defined in `src/api/main.py` | Vercel auto-detects `app.py`, `index.py`, `server.py`, `main.py`, `wsgi.py`, or `asgi.py` at the project root, in `src/`, or in `app/`. `src/api/main.py` is outside those locations, so the entrypoint must be declared explicitly. |
| UI | FastAPI serves `src/ui/static/` and mounts it at `/` | UI files must be included in the deployment. |
| UI API address | `src/ui/static/app.js` uses `window.location.origin` when the page is loaded over HTTP or HTTPS and the port is not `8501` | On the Vercel URL, the UI calls the same deployment. The HTML input initially says `http://127.0.0.1:8000`, and `app.js` replaces that value with the detected origin on startup. |
| Restaurant store | `data/processed/restaurants.parquet` exists locally, about 3.2 MB, 12,494 rows | `.gitignore` ignores `data/processed/*`. The file is not in the Git repository, so a Git deployment will not contain it. |
| Raw dataset cache | `data/raw/zomato_raw.parquet`, about 5.6 MB, ignored by Git | Not needed at runtime. Leave it out of the deployment. |
| Secrets | `.env` is ignored by Git | Put `LLM_API_KEY` in Vercel environment variables. |
| Dependencies | The repository contains both `pyproject.toml` and `requirements.txt` | When both files exist and there is no lockfile, Vercel installs dependencies from `pyproject.toml`. The runtime packages must be listed in `[project].dependencies` there. |
| Import chain | Importing `src.api.main` loads `src.ingestion.build_store`, which imports `src.ingestion.load_dataset`. `datasets` is imported only inside `load_raw_dataframe()` when ingestion downloads data from Hugging Face. | The deployed API loads the processed store without the `datasets` package. |
| Python | `pyproject.toml` requires Python `>=3.11`; local environment uses Python 3.13 | Vercel supports Python 3.12, 3.13, 3.14, and 3.15, and defaults to 3.12. Pin 3.13 to match the local environment. |
| Git remote | `origin` is `https://github.com/geeteshjadhav727-byte/Zomato-usecase.git`, branch `main` | The GitHub repository can be imported into Vercel for automatic deployments. |
| LLM failure behavior | A missing `LLM_API_KEY`, a Groq error, or unusable model output raises an error. Missing credentials return HTTP 503; other LLM errors return HTTP 502. | Production needs a valid Groq key for requests with `use_llm: true`. Heuristic ranking is available when the request sets `use_llm: false`. |
| CORS | FastAPI allows all origins | Same-origin UI requests work. Top-level middleware also causes Vercel to keep mounted static files inside the function, which is acceptable because FastAPI can still serve them. |

---

## 4. Vercel Constraints

| Constraint | Limit relevant here | Plan |
| --- | --- | --- |
| Python bundle size | 500 MB uncompressed for Python functions. Large Functions can raise this to 5 GB in beta. | Install only runtime dependencies and exclude design files, tests, caches, and the virtual environment. |
| Function duration | Fluid compute default is 300 seconds on Hobby, Pro, and Enterprise. Hobby maximum is 300 seconds. | Set `maxDuration` to 120 seconds. The UI aborts a recommendation request after 90 seconds. |
| Memory | Hobby: 2 GB. Pro and Enterprise: up to 4 GB. | Loading the 12,494-row store fits within 2 GB. |
| Filesystem | Read-only, with writable `/tmp` that is temporary to one instance | Ship the Parquet store with the deployment and only read it. |
| Python version | 3.12 by default; 3.13, 3.14, and 3.15 are supported | Pin 3.13 with `.python-version`. |
| Region | One region by default, `iad1` | Keep the default unless latency to Groq or users justifies another region. |

---

## 5. Preparation Changes

Complete these changes in the repository before deploying.

### 5.1 Declare the FastAPI entrypoint

Add this section to `pyproject.toml`:

```toml
[tool.vercel]
entrypoint = "src.api.main:app"
```

Vercel then loads the `app` object from `src/api/main.py`.

Pin Python 3.13 by creating `.python-version` at the project root:

```text
3.13
```

### 5.2 Add Vercel function configuration

Create `vercel.json` at the project root:

```json
{
  "$schema": "https://openapi.vercel.sh/vercel.json",
  "functions": {
    "src/api/main.py": {
      "maxDuration": 120,
      "includeFiles": "{data/processed/restaurants.parquet,src/ui/static/**}",
      "excludeFiles": "{.venv/**,.pytest_cache/**,tests/**,docs/**,stitch_zomato_ai_restaurant_recommender/**,data/raw/**,**/__pycache__/**,zomato_use_case.egg-info/**}"
    }
  }
}
```

`includeFiles` makes sure the restaurant store and UI assets are packaged with the function. `excludeFiles` keeps local environments, tests, documentation, design references, and the raw dataset cache out of the bundle.

Do not exclude `src/ui/static/**`. The UI is served from that directory.

### 5.3 Include the processed restaurant store

The API reads `DATA_PATH`, which defaults to `data/processed/restaurants.parquet`. Without that file, `/health` reports `status: "degraded"` and recommendation requests return HTTP 503.

Change `.gitignore` so the processed store can be committed:

```gitignore
# Data caches (keep folder structure via .gitkeep)
data/raw/*
!data/raw/.gitkeep
data/processed/*
!data/processed/.gitkeep
!data/processed/restaurants.parquet
```

Then commit `data/processed/restaurants.parquet`.

Keep `data/raw/zomato_raw.parquet` ignored. Runtime requests do not read it.

If the local processed store is missing, rebuild it before committing:

```bash
python -m src.ingestion.build_store
```

Alternative, if the Parquet file should stay out of Git: add a Vercel build command that runs `python -m src.ingestion.build_store` and downloads the Hugging Face dataset during the build. That approach depends on Hugging Face being reachable during every build, and it requires the `datasets` package at build time. Committing the processed file is the more predictable option.

### 5.4 Use a runtime dependency list

When a project contains both `pyproject.toml` and `requirements.txt` and has no lockfile, Vercel installs dependencies from `pyproject.toml` and does not use `requirements.txt`. List the runtime dependencies in `[project].dependencies` in `pyproject.toml`:

```toml
[project]
dependencies = [
  "pydantic>=2.6",
  "pydantic-settings>=2.2",
  "python-dotenv>=1.0",
  "pandas>=2.2",
  "pyarrow>=15.0",
  "openai>=1.30",
  "fastapi>=0.110",
]
```

If these packages are missing from `pyproject.toml`, the build can finish while the function fails on startup with `ModuleNotFoundError`, and every request returns `500 FUNCTION_INVOCATION_FAILED`.

`requirements.txt` contains the same runtime dependencies. `requirements-dev.txt` includes that file and adds the packages used for local ingestion, the local server, Streamlit, and tests.

Runtime dependencies:

```text
pydantic>=2.6
pydantic-settings>=2.2
python-dotenv>=1.0
pandas>=2.2
pyarrow>=15.0
openai>=1.30
fastapi>=0.110
```

| Package | Why it is needed |
| --- | --- |
| `pydantic`, `pydantic-settings`, `python-dotenv` | Settings, request validation, and response models |
| `pandas`, `pyarrow` | Load and filter `restaurants.parquet` |
| `openai` | Call the Groq OpenAI-compatible API |
| `fastapi` | Serve the API and let Vercel detect the FastAPI framework |

Leave these out of the Vercel install. They are listed in `requirements-dev.txt` for local use:

| Package | Reason |
| --- | --- |
| `datasets` | Used only when ingestion downloads the Hugging Face dataset. `src/ingestion/load_dataset.py` imports it inside `load_raw_dataframe()`. |
| `streamlit` | Used only by `streamlit run src/ui/app.py` |
| `uvicorn[standard]` | Vercel runs the ASGI app itself |
| `pytest`, `httpx` as a test dependency | Used by the test suite |

`uvicorn` can stay installed locally for development. It does not need to be part of the Vercel runtime.

### 5.5 Keep secrets out of the deployment

Confirm `.env` remains ignored:

```bash
git check-ignore -v .env
```

Set the Groq key in the Vercel project settings. Do not add the key to `vercel.json`, source files, or committed environment files.

### 5.6 Check the UI before upload

No UI code change is required for same-origin hosting. On startup, `app.js` sets the **API base URL** field from the page origin for deployed HTTP and HTTPS pages.

Confirm after deployment that **Advanced options → API base URL** shows `https://<project>.vercel.app`. If it shows `http://127.0.0.1:8000`, the browser is calling the visitor’s own machine and the status indicator reports a connection error.

---

## 6. Environment Variables

Set these in **Vercel → Project → Settings → Environment Variables** for **Production** and **Preview**.

| Variable | Value | Required | Purpose |
| --- | --- | --- | --- |
| `LLM_API_KEY` | Groq API key from [Groq console](https://console.groq.com/keys) | Yes, for AI ranking | Authenticates requests to Groq |
| `LLM_MODEL` | `openai/gpt-oss-120b` | Recommended | Model used for ranking and explanations |
| `LLM_BASE_URL` | `https://api.groq.com/openai/v1` | Recommended | OpenAI-compatible Groq endpoint |
| `DATA_PATH` | `data/processed/restaurants.parquet` | Recommended | Processed store, resolved relative to the project root |
| `CANDIDATE_LIMIT` | `15` | Optional | Maximum candidates sent to the LLM |
| `DEFAULT_TOP_K` | `5` | Optional | Default number of recommendations |

`API_BASE_URL` is read by the Streamlit host in `src/ui/app.py`. The FastAPI-served UI does not use it, so it does not need to be set on Vercel.

Mark `LLM_API_KEY` as sensitive. Environment variable changes apply to new deployments, so redeploy after adding or changing them.

Preview deployments should receive the same variables if preview URLs are used for testing. If a preview should avoid spending Groq quota, test it with **Use LLM ranking** turned off.

---

## 7. Deployment Steps

### Phase D1 — Prepare the repository

1. Apply the changes in section 5.
2. Install dependencies locally and run the test suite:

   ```bash
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements-dev.txt
   pip install -e .
   pytest
   ```

3. Start the API locally and check the UI:

   ```bash
   uvicorn src.api.main:app --reload
   ```

   Open `http://127.0.0.1:8000`, confirm `/health` reports the store as loaded, and submit one recommendation.

4. Confirm the files intended for deployment are tracked:

   ```bash
   git status --short
   git ls-files data/processed/restaurants.parquet vercel.json .python-version pyproject.toml requirements.txt src/ui/static src/ui/static/animations.js src/ui/static/vendor
   ```

5. Commit and push to `main` on GitHub. Commit only when that is requested as part of carrying out this plan.

**Exit condition:** GitHub `main` contains the entrypoint configuration, `vercel.json`, Python version pin, runtime dependencies, UI files, and `data/processed/restaurants.parquet`. It does not contain `.env`.

### Phase D2 — Create the Vercel project from GitHub

1. Sign in to [Vercel](https://vercel.com).
2. Choose **Add New → Project**.
3. Import `geeteshjadhav727-byte/Zomato-usecase`.
4. Set **Root Directory** to the repository root.
5. Set **Framework Preset** to **FastAPI** if Vercel offers it. Otherwise leave the preset that detects the Python project.
6. Leave the build and output settings at their defaults. The FastAPI preset does not need a custom output directory.
7. Add the environment variables from section 6 before the first deployment.
8. Select **Deploy**.

The first deployment of a new project goes to production.

**Exit condition:** The build finishes and Vercel shows a production URL such as `https://<project>.vercel.app`.

### Phase D3 — Alternative: deploy with the Vercel CLI

Use this when deploying from the local folder without waiting for a GitHub import.

```bash
npm install -g vercel
vercel login
vercel link
vercel env add LLM_API_KEY production
vercel deploy
vercel deploy --prod
```

The CLI uploads local files and respects `.gitignore`. The processed Parquet file must therefore be allowed by `.gitignore`, as described in section 5.3, or the upload will omit it.

Add the other variables from section 6 for production and preview as needed.

Use Vercel CLI 48.1.8 or later, which is the minimum named in Vercel’s FastAPI deployment guide.

**Exit condition:** `vercel deploy --prod` prints a production URL, and the uploaded deployment contains the restaurant store.

### Phase D4 — Verify the deployment

Run the checks in section 8 against the production URL.

**Exit condition:** Every required check in section 8 passes.

### Phase D5 — Enable ongoing deployments

With the GitHub integration connected:

- A push to `main` creates a production deployment.
- A push to another branch, or a pull request, creates a preview deployment.

After changing the restaurant data, rebuild the store locally, commit the updated `data/processed/restaurants.parquet`, and push. Vercel does not rebuild the store during a request.

---

## 8. Verification

Replace `https://<project>.vercel.app` with the deployment URL.

### 8.1 API checks

```powershell
curl.exe https://<project>.vercel.app/health

curl.exe "https://<project>.vercel.app/meta/locations?q=Banashankari"

curl.exe "https://<project>.vercel.app/meta/cuisines?q=Italian"

curl.exe -X POST https://<project>.vercel.app/recommend `
  -H "Content-Type: application/json" `
  -d "{\"location\":\"Banashankari\",\"budget\":\"medium\",\"cuisine\":\"Italian\",\"min_rating\":4.0,\"top_k\":3,\"use_llm\":false}"

curl.exe -X POST https://<project>.vercel.app/recommend `
  -H "Content-Type: application/json" `
  -d "{\"location\":\"Banashankari\",\"budget\":\"medium\",\"cuisine\":\"Italian\",\"min_rating\":4.0,\"top_k\":3,\"use_llm\":true,\"additional_preferences\":\"family-friendly\"}"
```

| Check | Expected result |
| --- | --- |
| `GET /health` | HTTP 200, `"status": "ok"`, `"store_loaded": true`, `"store_rows": 12494` unless the store was rebuilt with a different row count |
| `GET /meta/locations` | HTTP 200 and a non-empty `items` list |
| `GET /meta/cuisines` | HTTP 200 and a non-empty `items` list |
| `POST /recommend` with `use_llm: false` | HTTP 200, recommendation results, and `meta.fallback: true` |
| `POST /recommend` with `use_llm: true` | HTTP 200, results with explanations, and `meta.llm_used: true` |
| `GET /docs` | Swagger UI loads |
| Invalid budget, for example `"budget": "cheap"` | HTTP 422 validation response |

Each recommendation result should include restaurant name, cuisine, rating, estimated cost, and explanation.

### 8.2 UI checks

Open `https://<project>.vercel.app` in a browser.

| Check | Expected result |
| --- | --- |
| Page load | Dark recommendation UI appears, with styles, icons, and images |
| API status | Status indicator shows the API is available |
| Dropdowns | Location and cuisine lists load |
| API base URL | **Advanced options** shows the Vercel origin |
| AI recommendation | Location `Banashankari`, budget `medium`, cuisine `Italian`, minimum rating `4.0` returns cards with name, cuisine, rating, estimated cost, and explanation |
| Additional preference | Same search with `family-friendly` returns recommendations |
| Heuristic mode | Turning off **Use LLM ranking** returns results and indicates heuristic ranking |
| Empty result | Overly strict filters show the no-matches state and suggestions to relax filters |
| Validation | Submitting without a location shows the location validation message |
| Static assets | Browser network panel shows successful responses for `/styles.css`, `/app.js`, `/animations.js`, `/vendor/gsap.min.js`, `/vendor/SplitText.min.js`, `/images/empty-plate.webp`, and `/images/no-matches.webp` |
| Animations | The page entrance plays on load, and recommendation cards appear after a search |
| Initial state | The initial results panel shows “Find your next meal” without the former Location, Budget, and Cuisine hint chips |
| Explanations | Each recommendation card labels its explanation “Why this pick” in sentence case |
| Mobile width | The page remains usable at a narrow viewport |

Check the browser console for failed requests to `127.0.0.1`.

### 8.3 Logs

In the Vercel project, open **Logs** and confirm:

- Startup logs include `Loaded restaurant store` or `Restaurant store warm-loaded at startup`.
- `POST /recommend` requests finish without import errors or missing-file errors.
- Logs do not print `LLM_API_KEY`.

If the function bundle size is unclear, set `VERCEL_ANALYZE_BUILD_OUTPUT=1`, redeploy, and read the build log for the uncompressed function size and largest files.

---

## 9. Troubleshooting

| Symptom | Likely cause | Action |
| --- | --- | --- |
| Build cannot find a FastAPI app | Entrypoint is `src/api/main.py`, which Vercel does not auto-detect | Add `[tool.vercel] entrypoint = "src.api.main:app"` to `pyproject.toml` |
| Build fails because the function exceeds the size limit | Development packages, Streamlit, `.venv`, or design files were bundled | Use the runtime dependency list and `excludeFiles` from section 5. Check the build output analysis. |
| `/health` returns `"status": "degraded"` and says the processed store was not found | `restaurants.parquet` was ignored by Git or excluded from the bundle | Allow and commit the file, and keep it in `includeFiles` |
| Function fails during import with `ModuleNotFoundError: datasets` | An older copy of `src/ingestion/load_dataset.py` imports `datasets` at module level, and the runtime dependencies omit it | Use the version that imports `datasets` inside `load_raw_dataframe()` |
| Function fails during import with a missing `pandas`, `pyarrow`, `openai`, or `fastapi` module | Runtime dependencies are incomplete | Add the missing package to the dependency file Vercel installs |
| Every page and route returns `500 FUNCTION_INVOCATION_FAILED` | The function crashed while loading. A common cause is that Vercel installed dependencies from `pyproject.toml`, which did not list `fastapi` and the other runtime packages | Add the runtime dependencies to `[project].dependencies` in `pyproject.toml`, then check the runtime logs for `ModuleNotFoundError` |
| Every page and route still returns `500 FUNCTION_INVOCATION_FAILED` after the runtime dependencies are listed in `pyproject.toml` | Vercel loads `src/api/main.py` directly as the module `src.api.main`. That file imports `src.api.schemas`, which loads `src/api/__init__.py`. If that package file imports `app` from `src.api.main` before `main.py` has finished defining it, startup fails with `ImportError: cannot import name 'app' from 'src.api.main'` | Keep `src/api/__init__.py` from importing `src.api.main` |
| UI loads without styles or scripts | Static files are missing from the deployment, or requests for them are not reaching the files | Include `src/ui/static/**` and check `/styles.css`, `/app.js`, `/animations.js`, `/vendor/gsap.min.js`, and `/vendor/SplitText.min.js` directly |
| UI status says the API is unavailable, and requests go to `127.0.0.1:8000` | **API base URL** was changed to the local address | Set **API base URL** to the Vercel origin and reload |
| `POST /recommend` with AI ranking returns HTTP 503 and mentions `LLM_API_KEY` | Key is missing for that Vercel environment | Add `LLM_API_KEY` to Production or Preview and redeploy |
| `POST /recommend` returns HTTP 502 | Groq rejected the request, the model name is unavailable, or the model output could not be used | Check function logs, the key, `LLM_MODEL`, and `LLM_BASE_URL`. Retry with **Use LLM ranking** off to confirm filtering still works. |
| Recommendation request returns HTTP 504 `FUNCTION_INVOCATION_TIMEOUT` | The request exceeded the configured duration | Check Groq latency in logs. `maxDuration` of 120 seconds is within the Hobby limit of 300 seconds. |
| Preview URL asks for Vercel login | Deployment Protection is enabled | Sign in, or adjust protection for the preview if public access is intended |
| New environment variable has no effect | The deployment was created before the variable was saved | Redeploy |
| Cold start is slow on the first request | Python imports pandas, pyarrow, and other libraries when a new instance starts | Keep unused packages out of the deployment. Later requests on a warm instance reuse the loaded store. |

---

## 10. Security and Operations

- Store `LLM_API_KEY` only in Vercel environment variables.
- If a key was committed or exposed, revoke it in the Groq console and create a new key.
- The API is public. Anyone who can open the deployment can call `POST /recommend` and consume Groq quota while AI ranking is enabled. Watch Groq usage after publishing the URL.
- CORS currently allows every origin. That is acceptable for a public demo. Restrict `allow_origins` in `src/api/main.py` if only specific sites should call the API from a browser.
- `/docs` is public and documents the API. Leave it available for the demo unless public API documentation is unwanted.
- The deployed function only reads the Parquet store. Do not add runtime code that writes the store into the project directory.
- Roll back a bad production deployment from the Vercel **Deployments** page by promoting the previous successful deployment.

---

## 11. Files Changed for Deployment

| File | Change |
| --- | --- |
| `pyproject.toml` | Add `[tool.vercel] entrypoint = "src.api.main:app"` and list the runtime dependencies in `[project].dependencies` |
| `.python-version` | Add `3.13` |
| `vercel.json` | Set duration, include the store and UI assets, exclude unused files |
| `.gitignore` | Allow `data/processed/restaurants.parquet` to be committed |
| `data/processed/restaurants.parquet` | Commit the processed store |
| `requirements.txt` | Use runtime dependencies for the Vercel install |
| `requirements-dev.txt` | Keep ingestion, local server, Streamlit, and test dependencies for local development |
| `src/ingestion/load_dataset.py` | Import `datasets` only when ingestion downloads data |
| `README.md` | Install local dependencies from `requirements-dev.txt` and link this plan. Add the production URL after deployment. |

---

## 12. Deployment Checklist

### Prepare

- [ ] `pyproject.toml` points Vercel to `src.api.main:app`
- [ ] `pyproject.toml` lists the runtime dependencies, including `fastapi`, `pandas`, `pyarrow`, and `openai`
- [ ] `.python-version` contains `3.13`
- [ ] `vercel.json` includes the store and UI assets and sets `maxDuration`
- [ ] `.gitignore` allows `data/processed/restaurants.parquet`
- [ ] `data/processed/restaurants.parquet` is committed
- [ ] Vercel installs the runtime dependencies, including packages required by the API import chain
- [ ] `.env` is not committed
- [ ] Local `pytest` passes
- [ ] Local UI at `http://127.0.0.1:8000` returns recommendations

### Deploy

- [ ] GitHub repository is imported into Vercel, or the CLI project is linked
- [ ] Root directory is the repository root
- [ ] `LLM_API_KEY`, `LLM_MODEL`, and `LLM_BASE_URL` are set for Production
- [ ] `DATA_PATH`, `CANDIDATE_LIMIT`, and `DEFAULT_TOP_K` are set or left at their application defaults
- [ ] Production deployment succeeds

### Verify

- [ ] `/health` reports `store_loaded: true`
- [ ] `/meta/locations` and `/meta/cuisines` return items
- [ ] Heuristic recommendation request succeeds
- [ ] AI recommendation request succeeds and returns explanations
- [ ] UI loads with styles, images, and dropdowns
- [ ] UI calls the Vercel origin
- [ ] Empty and validation states appear correctly
- [ ] Function logs show the store loaded and contain no secret values
- [ ] Production URL is recorded for sharing
